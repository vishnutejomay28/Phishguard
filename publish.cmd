@echo off
setlocal
cd /d "%~dp0"
set "BRANCH=extension-integration"
set "REPO=https://github.com/vishnutejomay28/Phishguard"
set "FRONTEND=9960a89ff63dbb86e2381553c64b4d0efea3d72f"
set "CURRENT="
for /f "delims=" %%i in ('git branch --show-current') do set "CURRENT=%%i"
if not "%CURRENT%"=="%BRANCH%" (
    echo Open the original Phishguard-main working folder on branch %BRANCH%.
    exit /b 1
)
set "REMOTE="
for /f "delims=" %%i in ('git remote get-url origin') do set "REMOTE=%%i"
if not "%REMOTE%"=="%REPO%.git" (
    echo Unexpected remote. Check git remote -v before publishing.
    exit /b 1
)
for /f "delims=" %%i in ('git status --porcelain') do (
    echo Uncommitted changes. Review git status and commit intended files first.
    exit /b 1
)
git fetch origin || exit /b 1
set "TIP="
for /f "delims=" %%i in ('git rev-parse origin/Frontend') do set "TIP=%%i"
if not "%TIP%"=="%FRONTEND%" (
    echo Frontend has changed. Review git diff %FRONTEND% origin/Frontend before publishing.
    exit /b 1
)
git merge-base --is-ancestor 4c1416e21e38aeb226469a974151b9e85ac226bd origin/main
if errorlevel 1 (
    echo Expected backend history was not found in main. Check the remote with your team.
    exit /b 1
)
git merge --no-edit origin/main
if errorlevel 1 (
    echo Merge stopped. Run git status and follow README.md before retrying.
    exit /b 1
)
call start.cmd test || exit /b 1
git diff --check origin/main...HEAD || exit /b 1
git diff --stat origin/main...HEAD
git diff --quiet origin/main...HEAD
if not errorlevel 1 (
    echo No changes compared with main. Nothing to publish.
    exit /b 0
)
if /i "%~1"=="check" (
    echo Local check complete. Nothing was pushed.
    exit /b 0
)
git push -u origin HEAD:refs/heads/%BRANCH% || exit /b 1
echo Open a pull request into main at %REPO%/compare/main...%BRANCH%?expand=1
start "" "%REPO%/compare/main...%BRANCH%?expand=1"
