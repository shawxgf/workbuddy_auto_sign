@echo off
chcp 65001 >nul
:: 切换到脚本所在目录
cd /d "%~dp0"
:: 调用虚拟环境的 python 执行脚本
".venv\Scripts\python.exe" "sign_in.py"
if errorlevel 1 (
    echo.
    echo [失败] 退出码 %errorlevel%，请查看 logs\ 目录下的日志
)