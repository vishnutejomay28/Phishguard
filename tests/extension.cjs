const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const fixtures = JSON.parse(fs.readFileSync(0, "utf8"));
const [unknown, medium, high, low] = Object.keys(fixtures);
const read = file => fs.readFileSync("extension/" + file, "utf8");
const manifest = JSON.parse(read("manifest.json"));
const html = read(manifest.action.default_popup);
assert(manifest.host_permissions.includes("http://127.0.0.1/*"));

let receive, navigate, calls = 0, active = medium, offline = false, now = Date.now();
const data = {};
const chrome = {
    storage: { session: {
        get: async key => key ? { [key]: data[key] } : { ...data },
        remove: async keys => [keys].flat().forEach(k => delete data[k]),
        set: async values => Object.assign(data, values)
    } },
    webNavigation: {
        onCommitted: { addListener(fn) { navigate = fn; } },
        onHistoryStateUpdated: { addListener() {} }
    },
    tabs: { query: async () => [{ url: active }] },
    runtime: {
        onMessage: { addListener(fn) { receive = fn; } },
        sendMessage: message => new Promise(resolve => receive(message, {}, resolve))
    }
};
const fetch = async (endpoint, options) => {
    assert.equal(endpoint, "http://127.0.0.1:8000/analyze");
    assert.equal(options.method, "POST");
    calls++;
    if (offline) throw Error("offline");
    const { url } = JSON.parse(options.body);
    if (!fixtures[url]) return { ok: false, status: 422 };
    return { ok: true, json: async () => fixtures[url] };
};
const worker = vm.createContext({ chrome, fetch, URL, crypto, TextEncoder, AbortSignal,
    Date: { now: () => now } });
vm.runInContext(read(manifest.background.service_worker), worker);
const send = (url, type = "GET_ANALYSIS") => chrome.runtime.sendMessage({ url, type });
const elements = {}, events = {};
let tip, hover;
class Element {
    style = {};
    children = [];
    isConnected = true;
    closest() { return this; }
    replaceChildren() { this.children = []; }
    appendChild(el) { this.children.push(el); }
    addEventListener(name, fn) { this[name] = fn; }
    attachShadow() { return this.shadowRoot = { append(el) { this.firstChild = el; } }; }
    remove() { tip = null; }
}
const document = {
    getElementById(id) {
        assert(html.includes('id="' + id + '"'));
        return elements[id] ??= new Element();
    },
    createElement: () => new Element(),
    addEventListener(name, fn) { events[name] = fn; },
    documentElement: { append(el) { tip = el; } }
};

async function test() {
    await navigate({ frameId: 1, url: high });
    assert.equal(calls, 0);
    await Promise.all([navigate({ frameId: 0, url: medium }), send(medium)]);
    assert.equal(calls, 1);
    assert.equal((await send(medium + "#section")).cached, true);
    assert.equal((await send(medium, "ANALYZE_URL")).cached, false);
    assert.equal(calls, 2);
    now += 31000;
    assert.equal((await send(medium)).cached, false);
    assert.equal((await send("chrome://settings")).ok, false);
    assert.equal((await send("http://localhost/")).ok, false);
    assert.equal(worker.webURL("https://me:secret@example.com/#token"), "https://user@example.com/");

    vm.runInNewContext(read(manifest.content_scripts[0].js[0]), {
        chrome, document, window: { addEventListener() {} }, URL, Element,
        setTimeout(fn) { hover = fn; }, clearTimeout() { hover = null; }
    });
    const link = Object.assign(new Element(), { href: high });
    const event = { target: link, isTrusted: true };
    events.pointerover(event);
    await hover();
    assert.match(tip.shadowRoot.firstChild.textContent, /high risk · 60\/100/);
    events.pointerout(event);
    assert.equal(tip, null);
    events.pointerover(event);
    const pending = hover();
    events.pointerout(event);
    await pending;
    assert.equal(tip, null);

    const popup = vm.createContext({ document, chrome, URL });
    await vm.runInContext(read("popup.js"), popup);
    assert.equal(elements.statusBadge.textContent, "Medium risk");
    assert.match(elements.reasonsList.children[0].textContent, /\+20 · IP address/);
    for (const [url, label] of [[unknown, "Unknown"], [high, "High risk"], [low, "Low risk"]]) {
        active = url;
        await elements.refreshButton.click();
        assert.equal(elements.statusBadge.textContent, label);
    }
    assert(!JSON.stringify(data).includes("https://"));
    now += 590000;
    assert.equal((await send(low)).cached, true);
    now += 11000;
    assert.equal((await send(low)).cached, false);
    offline = true;
    await elements.refreshButton.click();
    assert.equal(elements.statusBadge.textContent, "Unavailable");
    assert.match(elements.message.textContent, /start.cmd/);
    assert.equal(elements.scoreText.textContent, "-- / 100");
    offline = false;
    assert.equal((await send(low)).cached, false);
    console.log("Worker, navigation, hover, popup, cache and error checks passed.");
}
test().then(() => process.exitCode = 0).catch(error => {
    console.error(error);
    process.exitCode = 1;
});
process.exitCode = 1;
