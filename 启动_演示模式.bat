@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 校园失物招领与二手交易平台 - 演示模式(SQLite)

REM ============================================================
REM  演示模式：SQLite，免装 MySQL，双击即用
REM  关键约定：一律使用项目内 venv\Scripts\python.exe（绝对路径），
REM            绝不使用 PATH 里的系统 python（本机是 Python 3.13/3.11，
REM            没有 Django，直接调用会报 ModuleNotFoundError）
REM ============================================================

set "PY=%~dp0venv\Scripts\python.exe"

if not exist "%PY%" (
    echo [初始化] 未发现项目虚拟环境，正在用 Python 3.9 创建...
    py -3.9 -m venv "%~dp0venv"
    if not exist "%PY%" (
        python -m venv "%~dp0venv"
    )
)
if not exist "%PY%" (
    echo [错误] 虚拟环境创建失败：请先安装 Python 3.9，再重新运行本脚本。
    pause
    exit /b 1
)

echo [0/4] 检查依赖 ...
"%PY%" -c "import django, MySQLdb, PIL" 2>nul
if errorlevel 1 (
    echo [初始化] 正在安装依赖（Django / mysqlclient / Pillow）...
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [错误] 依赖安装失败，请检查网络，或手动执行：
        echo        "%PY%" -m pip install -r requirements.txt
        pause
        exit /b 1
    )
)

call :check_port
if errorlevel 1 exit /b 1

set DJANGO_SETTINGS_MODULE=campus.settings_test

echo [1/4] 数据库迁移（SQLite）...
"%PY%" manage.py migrate --noinput
if errorlevel 1 (
    echo.
    echo [错误] migrate 失败，请确认依赖已正确安装。
    pause
    exit /b 1
)

echo [2/4] 初始化演示数据（幂等，可重复执行）...
"%PY%" scripts\init_demo.py

echo [3/4] 启动开发服务器 ...
echo.
echo ============================================================
echo  访问地址: http://127.0.0.1:8000/      数据库: SQLite 演示库
echo  管理员:   admin / admin123456        后台: /admin/
echo  学生:     xiedaochi / 123456 （谢道驰 24071120525）
echo  演示用户: xiaoming / xiaohong / agou，密码均为 123456
echo ============================================================
echo.
echo [4/4] 服务就绪后浏览器会自动打开；关闭本窗口即停止服务。
echo.

REM 延迟 4 秒再开浏览器，避免"服务未起、页面先报无法访问"
start "" /min cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000/"
"%PY%" manage.py runserver 127.0.0.1:8000

pause
exit /b 0

:check_port
netstat -ano | findstr /C:"127.0.0.1:8000" | findstr /C:"LISTENING" >nul
if errorlevel 1 exit /b 0
echo.
echo [提示] 8000 端口已被占用：
netstat -ano | findstr /C:"127.0.0.1:8000" | findstr /C:"LISTENING"
set "KILL="
set /p KILL=结束该进程并继续启动？(Y/N):
if /i not "%KILL%"=="Y" (
    echo [退出] 请先释放 8000 端口，或直接访问已在运行的服务。
    exit /b 1
)
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /C:"127.0.0.1:8000" ^| findstr /C:"LISTENING"') do taskkill /F /PID %%a >nul 2>nul
timeout /t 1 >nul
exit /b 0
