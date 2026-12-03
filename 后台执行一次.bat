@echo off
chcp 936 >nul
cd /d "%~dp0"
if not exist "logs" mkdir "logs"
if not exist ".venv\Scripts\python.exe" (
    echo 运行环境不存在，请先双击「安装依赖.bat」
    exit /b 1
)
".venv\Scripts\python.exe" "main.py" --run-once --headless >> "logs\task.log" 2>&1
exit /b %errorlevel%
