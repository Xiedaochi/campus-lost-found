@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM ============================================================
REM  演示模式：SQLite，免安装/启动 MySQL，双击即用
REM  首次运行会自动创建 venv、安装依赖、迁移并灌入演示数据
REM ============================================================

REM ---- 选择 Python 解释器：优先项目内 venv，其次系统 Python39 ----
set "PY=venv\Scripts\python.exe"
if not exist "%PY%" (
    echo [初始化] 未发现 venv，正在用 Python 3.9 创建虚拟环境...
    py -3.9 -m venv venv
    if not exist "venv\Scripts\python.exe" (
        echo [警告] py -3.9 创建失败，尝试直接用 python 创建...
        python -m venv venv
    )
)
if exist "venv\Scripts\python.exe" (
    set "PY=venv\Scripts\python.exe"
) else (
    echo [提示] venv 创建失败，回退使用系统 python（需已装 Django）...
    set "PY=python"
)

REM ---- 首次运行自动安装依赖（已安装则秒过）----
"%PY%" -c "import django, MySQLdb, PIL" 2>nul
if errorlevel 1 (
    echo [初始化] 正在安装依赖（Django / mysqlclient / Pillow）...
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [错误] 依赖安装失败，请检查网络，或手动执行：%PY% -m pip install -r requirements.txt
        pause
        exit /b 1
    )
)

set DJANGO_SETTINGS_MODULE=campus.settings_test

echo [1/3] 数据库迁移（SQLite）...
"%PY%" manage.py migrate --noinput
if errorlevel 1 (
    echo.
    echo [错误] migrate 失败，请确认依赖已正确安装。
    pause
    exit /b 1
)

echo [2/3] 初始化演示数据（幂等，可重复执行）...
"%PY%" scripts\init_demo.py

echo [3/3] 启动开发服务器 ...
echo.
echo ============================================================
echo  访问地址: http://127.0.0.1:8000/
echo  管理员:   admin / admin123456
echo  学生:     xiedaochi / 123456 （谢道驰 24071120525）
echo  演示用户: xiaoming / xiaohong / agou，密码均为 123456
echo ============================================================
echo.
start "" http://127.0.0.1:8000/
"%PY%" manage.py runserver 127.0.0.1:8000

pause
