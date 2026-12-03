# -*- coding: utf-8 -*-
"""生成 GBK 编码的批处理文件（Windows 中文控制台不乱码）。"""
from __future__ import annotations

from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

FILES = {}

FILES["安装依赖.bat"] = r"""@echo off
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
"""

FILES["启动软件.bat"] = r"""@echo off
chcp 936 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
    echo 运行环境不存在，请先双击「安装依赖.bat」
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" "main.py"
exit
"""

FILES["后台执行一次.bat"] = r"""@echo off
chcp 936 >nul
cd /d "%~dp0"
if not exist "logs" mkdir "logs"
if not exist ".venv\Scripts\python.exe" (
    echo 运行环境不存在，请先双击「安装依赖.bat」
    exit /b 1
)
".venv\Scripts\python.exe" "main.py" --run-once --headless >> "logs\task.log" 2>&1
exit /b %errorlevel%
"""

FILES["注册每日计划任务.bat"] = r"""@echo off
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
"""

FILES["删除计划任务.bat"] = r"""@echo off
chcp 936 >nul
schtasks /delete /tn "抖音续火花-每日" /f
if errorlevel 1 (
    echo 没有找到名为「抖音续火花-每日」的计划任务
) else (
    echo 已删除
)
pause
"""


def main() -> None:
    for name, content in FILES.items():
        data = content.replace("\r\n", "\n").replace("\n", "\r\n").encode("gbk")
        (BASE / name).write_bytes(data)
        print("wrote", name)


if __name__ == "__main__":
    main()
