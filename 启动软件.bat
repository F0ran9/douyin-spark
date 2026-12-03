@echo off
chcp 936 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo 运行环境不存在，请先双击「安装依赖.bat」
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "main.py"
exit
