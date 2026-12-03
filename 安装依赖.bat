@echo off
chcp 936 >nul
cd /d "%~dp0"
echo ==========================================
echo   抖音续火花助手 - 安装运行环境
echo ==========================================
if exist ".venv\Scripts\python.exe" goto INSTALL
echo 正在创建虚拟环境...
where py >nul 2>nul
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
    echo [失败] 未找到 Python 3，请先安装 Python 3.10+ 并勾选 Add to PATH
    pause
    exit /b 1
)
:INSTALL
echo 正在检查依赖（首次约 1-3 分钟）...
".venv\Scripts\python.exe" -m pip install -U pip
".venv\Scripts\python.exe" -m pip install playwright
if errorlevel 1 (
    echo [失败] 依赖安装失败，可换国内镜像重试：
    echo    .venv\Scripts\python.exe -m pip install playwright -i https://pypi.tuna.tsinghua.edu.cn/simple
    pause
    exit /b 1
)
echo.
echo 安装完成。双击「启动软件.bat」开始使用。
pause
