@echo off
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
