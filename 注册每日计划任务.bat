@echo off
chcp 936 >nul
cd /d "%~dp0"
set "TASKNAME=抖音续火花-每日"
set "RUNAT=%~1"
if "%RUNAT%"=="" set /p RUNAT=请输入每天执行时间（24 小时制，如 09:30）：
if "%RUNAT%"=="" (
    echo 未输入时间，已取消
    pause
    exit /b 1
)
schtasks /create /tn "%TASKNAME%" /tr "\"%~dp0.venv\Scripts\pythonw.exe\" \"%~dp0main.py\" --run-once --headless" /sc daily /st %RUNAT% /f
if errorlevel 1 (
    echo [失败] 创建失败，请右键选择「以管理员身份运行」
) else (
    echo 已创建计划任务：每天 %RUNAT% 自动执行（需要电脑开机并已登录 Windows）
    echo 注意：计划任务与软件常驻不要同时使用，两者会争用浏览器资料。
)
pause
