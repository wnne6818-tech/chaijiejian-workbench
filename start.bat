@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

echo ========================================================
echo   拆解剪 · 视频号国学历史与养生图书带货工作台 (Windows)
echo ========================================================
echo.

rem 0. 自动同步 GitHub 最新代码 (不影响本地数据库、书摘和 API Key)
if /I "%~1"=="--skip-pull" goto after_pull
if not exist ".git" goto no_git_dir
where git >nul 2>&1
if errorlevel 1 goto no_git_cmd

set "OLD_HEAD="
for /f "delims=" %%H in ('git rev-parse HEAD 2^>nul') do set "OLD_HEAD=%%H"
echo [0/3] 正在检查 GitHub 最新更新...
git pull --ff-only origin main
if errorlevel 1 (
    echo [提示] 自动拉取更新未成功，可能是离线或存在本地改动，将继续使用当前版本启动。
    echo.
    goto after_pull
)
set "NEW_HEAD="
for /f "delims=" %%H in ('git rev-parse HEAD 2^>nul') do set "NEW_HEAD=%%H"
if not defined OLD_HEAD goto after_pull
if not defined NEW_HEAD goto after_pull
if "%OLD_HEAD%"=="%NEW_HEAD%" (
    echo [0/3] 当前已是最新版本。
    goto after_pull
)
echo [0/3] 已成功更新至最新版本: %NEW_HEAD:~0,7%
git diff --name-only %OLD_HEAD% %NEW_HEAD% | findstr /I /X "start.bat" >nul 2>&1
if not errorlevel 1 (
    echo [提示] 检测到启动脚本自身已更新，正在自动重新启动...
    start "" "%~f0" --skip-pull
    exit /b 0
)
goto after_pull

:no_git_dir
echo [提示] 当前目录不是 git 克隆仓库，跳过自动更新。
echo        如需每次双击自动同步最新版，请使用 git clone 获取仓库。
echo.
goto after_pull

:no_git_cmd
echo [提示] 未检测到 git 命令，跳过自动更新。
echo        如需自动更新，可运行: winget install Git.Git
echo.

:after_pull

rem 1. 检测 Python (优先 python，回退 py -3)
set "PY_CMD="
where python >nul 2>&1
if not errorlevel 1 (
    python --version >nul 2>&1
    if not errorlevel 1 set "PY_CMD=python"
)
if not defined PY_CMD (
    where py >nul 2>&1
    if not errorlevel 1 (
        py -3 --version >nul 2>&1
        if not errorlevel 1 set "PY_CMD=py -3"
    )
)
if not defined PY_CMD (
    echo [错误] 未检测到 Python 3.10+，请先安装并勾选 "Add Python to PATH"。
    echo 下载地址: https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

rem 2. 检测 Node.js / npm.cmd (绕过 PowerShell .ps1 脚本策略限制)
where npm.cmd >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Node.js / npm.cmd，请先安装 Node.js 18+。
    echo 下载地址: https://nodejs.org/
    echo.
    pause
    exit /b 1
)

rem 3. 检测 FFmpeg (仅提醒，不阻断启动)
where ffmpeg >nul 2>&1
if errorlevel 1 (
    echo [提示] 未检测到 FFmpeg，工作台仍可启动，但渲染 MP4 成片前请先安装：
    echo        winget install Gyan.FFmpeg
    echo        安装后请重新打开终端或重启本脚本。
    echo.
)

rem 4. 智能同步后端依赖 (首次或 requirements.txt 有变化时自动安装)
set "REQ_HASH="
%PY_CMD% -c "import hashlib; print(hashlib.sha256(open('backend/requirements.txt','rb').read()).hexdigest())" > "%TEMP%\cjj_req_hash.txt" 2>nul
if exist "%TEMP%\cjj_req_hash.txt" set /p REQ_HASH=<"%TEMP%\cjj_req_hash.txt"
del "%TEMP%\cjj_req_hash.txt" >nul 2>&1
set "OLD_REQ_HASH="
if exist "backend\.venv\.req_sha256" set /p OLD_REQ_HASH=<"backend\.venv\.req_sha256"

if not exist "backend\.venv\Scripts\python.exe" (
    echo [1/3] 首次运行：正在创建 Python 虚拟环境并安装后端依赖...
    %PY_CMD% -m venv "backend\.venv"
    if errorlevel 1 (
        echo [错误] 创建 Python 虚拟环境失败，请检查 Python 安装是否完整。
        pause
        exit /b 1
    )
    "backend\.venv\Scripts\python.exe" -m pip install -r "backend\requirements.txt"
    if errorlevel 1 (
        echo [错误] 后端依赖安装失败，请检查网络连接后重试。
        pause
        exit /b 1
    )
    if defined REQ_HASH echo %REQ_HASH%>"backend\.venv\.req_sha256"
) else if not "%REQ_HASH%"=="%OLD_REQ_HASH%" (
    echo [1/3] 检测到后端依赖有更新，正在自动补装...
    "backend\.venv\Scripts\python.exe" -m pip install -r "backend\requirements.txt"
    if errorlevel 1 (
        echo [错误] 后端依赖更新失败，请检查网络连接后重试。
        pause
        exit /b 1
    )
    if defined REQ_HASH echo %REQ_HASH%>"backend\.venv\.req_sha256"
) else (
    echo [1/3] 后端依赖已是最新，跳过安装。
)

rem 5. 智能同步前端依赖 (首次或 package.json 有变化时自动安装)
set "PKG_HASH="
%PY_CMD% -c "import hashlib; print(hashlib.sha256(open('frontend/package.json','rb').read()).hexdigest())" > "%TEMP%\cjj_pkg_hash.txt" 2>nul
if exist "%TEMP%\cjj_pkg_hash.txt" set /p PKG_HASH=<"%TEMP%\cjj_pkg_hash.txt"
del "%TEMP%\cjj_pkg_hash.txt" >nul 2>&1
set "OLD_PKG_HASH="
if exist "frontend\node_modules\.pkg_sha256" set /p OLD_PKG_HASH=<"frontend\node_modules\.pkg_sha256"

if not exist "frontend\node_modules" (
    echo [2/3] 首次运行：正在安装前端依赖...
    pushd "frontend"
    call npm.cmd install
    if errorlevel 1 (
        popd
        echo [错误] 前端依赖安装失败，请检查网络连接后重试。
        pause
        exit /b 1
    )
    popd
    if defined PKG_HASH echo %PKG_HASH%>"frontend\node_modules\.pkg_sha256"
) else if not "%PKG_HASH%"=="%OLD_PKG_HASH%" (
    echo [2/3] 检测到前端依赖有更新，正在自动补装...
    pushd "frontend"
    call npm.cmd install
    if errorlevel 1 (
        popd
        echo [错误] 前端依赖更新失败，请检查网络连接后重试。
        pause
        exit /b 1
    )
    popd
    if defined PKG_HASH echo %PKG_HASH%>"frontend\node_modules\.pkg_sha256"
) else (
    echo [2/3] 前端依赖已是最新，跳过安装。
)

echo.
echo [3/3] 正在启动后端服务 (http://127.0.0.1:8000) ...
start "ChaiJieJian-Backend" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

echo [3/3] 正在启动前端服务 (http://localhost:5173) ...
start "ChaiJieJian-Frontend" /D "%~dp0frontend" cmd /k "npm.cmd run dev"

echo.
echo 等待后端 8000 端口初始化就绪（首次生成国风示范图约需 10-25 秒）...
%PY_CMD% -c "import time,urllib.request; exec('ok=False\nfor _ in range(30):\n try: urllib.request.urlopen(\"http://127.0.0.1:8000/api/v1/health\",timeout=2); ok=True; break\n except Exception: time.sleep(1)\nprint(\"Backend ready\" if ok else \"Backend still starting, refresh F5 shortly.\")')" 2>nul
start "" "http://localhost:5173"

echo.
echo 已启动完成！
echo   - 前端工作台: http://localhost:5173
echo   - 手机扫码快采: 请打开工作台「对标采集中心 → 手机扫码 / Excel导入」
echo   - 后端 API 文档: http://127.0.0.1:8000/docs
echo.
echo 以后想同步最新版：先关闭上面两个弹窗，再重新双击本文件即可。
echo.
pause
