# -*- coding: utf-8 -*-
"""生成 exe 版配套的两个计划任务 bat（GBK 编码，双击可用）。"""
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

SET_TASK = """@echo off
chcp 936 >nul
set "EXE=%~dp0抖音续火花.exe"
if not exist "%EXE%" (
  echo [错误] 没找到 抖音续火花.exe，请把本文件放到 exe 同一个文件夹再双击。
  pause
  exit /b 1
)
echo 将注册每日计划任务：每天 09:30 后台执行一次（要求已扫码登录过）
schtasks /Create /TN "抖音续火花-每日" /TR "\\"%EXE%\\" --run-once --headless" /SC DAILY /ST 09:30 /F
if %errorlevel% neq 0 (
  echo.
  echo 注册失败：可能被安全软件拦截，或需要以管理员身份运行本文件。
) else (
  echo.
  echo 注册成功。查看：任务计划程序 -^> 任务计划程序库 -^> 抖音续火花-每日
)
echo.
pause
"""

DEL_TASK = """@echo off
chcp 936 >nul
schtasks /Delete /TN "抖音续火花-每日" /F
if %errorlevel% neq 0 (
  echo.
  echo 没有可删除的任务，或删除失败（可能需要管理员身份）。
) else (
  echo.
  echo 已删除每日任务。
)
echo.
pause
"""


def write(name: str, text: str) -> None:
    for folder in (BASE, BASE / "dist"):
        path = folder / name
        path.write_text(text, encoding="gbk")
        print("wrote:", path)


if __name__ == "__main__":
    write("设置每天定时.bat", SET_TASK)
    write("取消每天定时.bat", DEL_TASK)
