@echo off
chcp 936 >nul
schtasks /delete /tn "抖音续火花-每日" /f
if errorlevel 1 (
    echo 没有找到名为「抖音续火花-每日」的计划任务
) else (
    echo 已删除
)
pause
