@echo off
chcp 936 >nul
set "EXE=%~dp0抖音续火花.exe"
if not exist "%EXE%" (
  echo [错误] 没找到 抖音续火花.exe，请把本文件放到 exe 同一个文件夹再双击。
  pause
  exit /b 1
)
echo 将注册每日计划任务：每天 09:30 后台执行一次（要求已扫码登录过）
schtasks /Create /TN "抖音续火花-每日" /TR "\"%EXE%\" --run-once --headless" /SC DAILY /ST 09:30 /F
if %errorlevel% neq 0 (
  echo.
  echo 注册失败：可能被安全软件拦截，或需要以管理员身份运行本文件。
) else (
  echo.
  echo 注册成功。查看：任务计划程序 -^> 任务计划程序库 -^> 抖音续火花-每日
)
echo.
pause
