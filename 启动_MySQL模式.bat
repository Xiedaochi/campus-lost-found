@echo off
chcp 65001 >nul
cd /d "%~dp0"

REM ============================================================
REM  正式模式：MySQL 9.x（127.0.0.1:3306 root/123456）
REM  前置条件（本机已配置好，换电脑时需确认）：
REM    1. MySQL 服务已启动（服务名 MySQL94，或 net start MySQL94）
REM    2. 已建库：CREATE DATABASE campus_lost_found DEFAULT CHARSET utf8mb4;
REM    3. 依赖已安装（本脚本首次会自动创建 venv 并安装）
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
    echo [提示] venv 创建失败，回退使用系统 python（需已装 Django 与 mysqlclient）...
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

set DJANGO_SETTINGS_MODULE=campus.settings

echo [0/3] 检查 MySQL 服务与连接 ...
"%PY%" -c "import MySQLdb; c=MySQLdb.connect(host='127.0.0.1',port=3306,user='root',password='123456',charset='utf8mb4'); print('MySQL 连接成功，版本:', c.get_server_info()); c.close()"
if errorlevel 1 (
    echo.
    echo [错误] 无法连接 MySQL（127.0.0.1:3306 root/123456）。
    echo        请先启动 MySQL 服务：以管理员身份运行  net start MySQL94
    echo        并确认已建库 campus_lost_found（utf8mb4）。
    pause
    exit /b 1
)

echo [1/3] 数据库迁移（MySQL campus_lost_found）...
"%PY%" manage.py migrate --noinput
if errorlevel 1 (
    echo.
    echo [错误] migrate 失败，请确认 MySQL 已启动、库已创建、账号密码正确。
    pause
    exit /b 1
)

echo [2/3] 初始化演示数据（幂等，可重复执行）...
"%PY%" scripts\init_demo.py

echo [3/3] 启动开发服务器 ...
echo.
echo ============================================================
echo  访问地址: http://127.0.0.1:8000/  （数据库：MySQL campus_lost_found）
echo  管理员:   admin / admin123456
echo  学生:     xiedaochi / 123456 （谢道驰 24071120525）
echo ============================================================
echo.
start "" http://127.0.0.1:8000/
"%PY%" manage.py runserver 127.0.0.1:8000

pause
