@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在更新双色球数据并重新打包看板...
python scripts\update_data.py
if errorlevel 1 (
  echo.
  echo 更新失败：请检查网络连接与 Python 环境。
  pause
  exit /b 1
)
echo.
echo 更新完成，按任意键关闭。
pause >nul