@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

echo ========================================================
echo   拆解剪 · 视频号国学历史与养生图书带货工作台 (Windows)
echo ========================================================
echo.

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

rem 4. 首次运行自动创建后端虚拟环境并安装依赖
if not exist "backend\.venv\Scripts\python.exe" (
    echo [1/2] 首次运行：正在创建 Python 虚拟环境并安装后端依赖...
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
) else (
    echo [1/2] 检测到后端虚拟环境，跳过安装。
)

rem 5. 首次运行自动安装前端依赖
if not exist "frontend\node_modules" (
    echo [2/2] 首次运行：正在安装前端依赖...
    pushd "frontend"
    call npm.cmd install
    if errorlevel 1 (
        popd
        echo [错误] 前端依赖安装失败，请检查网络连接后重试。
        pause
        exit /b 1
    )
    popd
) else (
    echo [2/2] 检测到前端依赖，跳过安装。
)

echo.
echo 正在启动后端服务 (http://127.0.0.1:8000) ...
start "ChaiJieJian-Backend" /D "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000"

echo 正在启动前端服务 (http://localhost:5173) ...
start "ChaiJieJian-Frontend" /D "%~dp0frontend" cmd /k "npm.cmd run dev"

echo.
echo 等待服务就绪后自动打开浏览器...
timeout /t 4 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo 已启动完成！
echo   - 前端工作台: http://localhost:5173
echo   - 后端 API 文档: http://127.0.0.1:8000/docs
echo.
echo 停止服务：直接关闭 "ChaiJieJian-Backend" 和 "ChaiJieJian-Frontend" 两个窗口即可。
echo.
pause
