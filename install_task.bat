@echo off
chcp 65001 >nul
setlocal EnableExtensions

REM ============================================================
REM WorkBuddy 自动签到 - Windows 任务计划程序安装/卸载脚本
REM
REM 用法：
REM   install_task.bat install     创建每天 12:30 自动运行的计划任务
REM   install_task.bat uninstall   卸载计划任务
REM   install_task.bat status      查看当前任务状态
REM   install_task.bat run         立即运行一次（用于测试）
REM   install_task.bat log         打开日志目录
REM ============================================================

set "SCRIPT_DIR=%~dp0"
set "TASK_NAME=WorkBuddyAutoSignIn"
set "PYTHON=%SCRIPT_DIR%.venv\Scripts\pythonw.exe"
set "SCRIPT=%SCRIPT_DIR%sign_in.py"
set "TRIGGER_TIME=12:30"

REM 解析子命令
set "CMD=%~1"
if "%CMD%"=="" set "CMD=install"

echo.
echo ============================================================
echo  WorkBuddy 自动签到 - 计划任务管理
echo ============================================================
echo.

REM 基本环境检查
if not exist "%PYTHON%" (
    echo [错误] 找不到 Python: %PYTHON%
    echo        请先在 .venv 中安装依赖：.venv\Scripts\pip install -r requirements.txt
    exit /b 1
)
if not exist "%SCRIPT%" (
    echo [错误] 找不到脚本: %SCRIPT%
    exit /b 1
)

if /i "%CMD%"=="install" goto :install
if /i "%CMD%"=="uninstall" goto :uninstall
if /i "%CMD%"=="status" goto :status
if /i "%CMD%"=="run" goto :run
if /i "%CMD%"=="log" goto :openlog
goto :usage

:install
echo [1/3] 准备创建计划任务...
echo   - 任务名: %TASK_NAME%
echo   - 执行时间: 每天 %TRIGGER_TIME%
echo   - Python: %PYTHON%
echo   - 脚本: %SCRIPT%
echo.

REM 先尝试删除旧任务（即使不存在也不报错）
schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1

REM 创建任务
REM 说明：
REM   /SC DAILY           每天
REM   /ST 12:30           开始时间
REM   /RL HIGHEST         以最高权限运行
REM   /F                  强制覆盖
REM   /TR                 任务执行的命令
schtasks /Create ^
    /TN "%TASK_NAME%" ^
    /TR "\"%PYTHON%\" \"%SCRIPT%\" --quiet" ^
    /SC DAILY ^
    /ST %TRIGGER_TIME% ^
    /RL HIGHEST ^
    /F
if errorlevel 1 (
    echo.
    echo [失败] 任务创建失败，请以管理员身份运行此脚本
    exit /b 1
)

echo.
echo [2/3] 验证任务已创建...
schtasks /Query /TN "%TASK_NAME%" /FO LIST
if errorlevel 1 (
    echo [失败] 任务创建后无法查询
    exit /b 1
)

echo.
echo [3/3] 提示信息
echo   ✓ 计划任务安装成功
echo   ✓ 每天 %TRIGGER_TIME% 将自动执行签到
echo   ✓ 日志位置: %SCRIPT_DIR%logs\
echo.
echo   后续操作：
echo     install_task.bat status     查看任务状态
echo     install_task.bat run        立即运行一次（测试）
echo     install_task.bat log        打开日志目录
echo     install_task.bat uninstall  卸载定时任务
echo.
exit /b 0

:uninstall
echo 正在卸载计划任务「%TASK_NAME%」...
schtasks /Delete /TN "%TASK_NAME%" /F
if errorlevel 1 (
    echo [失败] 任务删除失败（可能本来就不存在）
    exit /b 1
)
echo [成功] 计划任务已卸载
exit /b 0

:status
echo 当前任务状态：
echo.
schtasks /Query /TN "%TASK_NAME%" /V /FO LIST
if errorlevel 1 (
    echo [提示] 任务不存在，可以执行 install_task.bat install 创建
)
exit /b 0

:run
echo 立即运行一次签到（不修改任务计划）...
echo.
"%PYTHON%" "%SCRIPT%" %2 %3 %4
exit /b %errorlevel%

:openlog
if not exist "%SCRIPT_DIR%logs" (
    echo 日志目录不存在: %SCRIPT_DIR%logs
    echo （请先运行一次签到脚本生成日志）
    exit /b 1
)
start "" explorer "%SCRIPT_DIR%logs"
exit /b 0

:usage
echo 用法: %~nx0 {install^|uninstall^|status^|run^|log}
echo.
echo   install    创建每天 %TRIGGER_TIME% 自动签到的计划任务
echo   uninstall  卸载计划任务
echo   status     查看任务状态
echo   run        立即运行一次（测试用）
echo   log        打开日志目录
exit /b 1
