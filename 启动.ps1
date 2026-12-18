<#
  校园失物招领与二手交易平台 —— 一键启动（PowerShell 版）
  ------------------------------------------------------------------
  用法：
    .\启动.ps1               演示模式（SQLite，默认，答辩/课堂用）
    .\启动.ps1 -Mode mysql   正式模式（MySQL campus_lost_found）

  说明：始终调用项目内 venv\Scripts\python.exe，不依赖 PATH 上的 python，
        避免误用系统 Python（本机为 3.13/3.11，未安装 Django）。
#>
[CmdletBinding()]
param(
    [ValidateSet('demo', 'mysql')]
    [string]$Mode = 'demo'
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
Set-Location -LiteralPath $root
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

$py = Join-Path $root 'venv\Scripts\python.exe'

# ---- 1) 虚拟环境 ----
if (-not (Test-Path -LiteralPath $py)) {
    Write-Host '[初始化] 未发现 venv，正在创建（需要 Python 3.9）...' -ForegroundColor Yellow
    & py -3.9 -m venv (Join-Path $root 'venv')
    if (-not (Test-Path -LiteralPath $py)) {
        throw '虚拟环境创建失败：请先安装 Python 3.9，再重新运行本脚本。'
    }
}

# ---- 2) 依赖自检 ----
& $py -c "import django, MySQLdb, PIL" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host '[初始化] 正在安装依赖（Django / mysqlclient / Pillow）...' -ForegroundColor Yellow
    & $py -m pip install -r (Join-Path $root 'requirements.txt')
    if ($LASTEXITCODE -ne 0) { throw '依赖安装失败，请检查网络后重试。' }
}

# ---- 3) 端口占用检查 ----
$listener = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
    $ownerPid = $listener.OwningProcess
    Write-Host "[提示] 8000 端口已被进程 $ownerPid 占用。" -ForegroundColor Yellow
    $ans = Read-Host '结束该进程并继续启动？(Y/N)'
    if ($ans -notmatch '^[Yy]') {
        Write-Host '[退出] 请先释放 8000 端口，或直接访问已在运行的服务。'
        return
    }
    Stop-Process -Id $ownerPid -Force
    Start-Sleep -Seconds 1
}

# ---- 4) 数据库模式 ----
if ($Mode -eq 'mysql') {
    $env:DJANGO_SETTINGS_MODULE = 'campus.settings'
    Write-Host '[1/4] 检查 MySQL 连接 ...' -ForegroundColor Cyan
    & $py -c "import MySQLdb; c=MySQLdb.connect(host='127.0.0.1',port=3306,user='root',password='123456',charset='utf8mb4'); print('MySQL 连接成功'); c.close()"
    if ($LASTEXITCODE -ne 0) {
        throw '无法连接 MySQL（127.0.0.1:3306 root/123456）：请先启动服务 MySQL94，并确认已建库 campus_lost_found。'
    }
    $dbDesc = 'MySQL campus_lost_found'
}
else {
    $env:DJANGO_SETTINGS_MODULE = 'campus.settings_test'
    $dbDesc = 'SQLite 演示库'
}

Write-Host '[2/4] 数据库迁移 ...' -ForegroundColor Cyan
& $py manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'migrate 失败，请查看上方报错。' }

Write-Host '[3/4] 初始化演示数据（幂等）...' -ForegroundColor Cyan
& $py (Join-Path $root 'scripts\init_demo.py')

Write-Host '[4/4] 启动开发服务器 ...' -ForegroundColor Cyan
Write-Host ''
Write-Host "  访问地址: http://127.0.0.1:8000/    数据库: $dbDesc" -ForegroundColor Green
Write-Host '  管理员:   admin / admin123456      后台: /admin/'
Write-Host '  学生:     xiedaochi / 123456 （谢道驰 24071120525）'
Write-Host '  演示用户: xiaoming / xiaohong / agou，密码均为 123456'
Write-Host ''
Write-Host '  服务就绪后浏览器会自动打开；在本窗口按 Ctrl+C 停止服务。'
Write-Host ''

# 延迟 4 秒再开浏览器，避免"服务未起、页面先报无法访问"
Start-Process -FilePath 'powershell' -WindowStyle Hidden -ArgumentList @(
    '-NoProfile', '-Command', 'Start-Sleep -Seconds 4; Start-Process "http://127.0.0.1:8000/"'
)

& $py manage.py runserver 127.0.0.1:8000
