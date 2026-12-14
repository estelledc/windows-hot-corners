@echo off
chcp 65001 >nul
taskkill /IM HotCorners.exe /F >nul 2>&1
echo 触发角已停止（下次可从开始菜单重新启动）
timeout /t 2 >nul
