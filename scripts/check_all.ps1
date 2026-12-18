# -*- coding: utf-8 -*-
# 一键质量门槛（对应 PDF 阶段4 CI 检查 / 阶段6 测试与验收）。
# 依次执行：Django 系统检查 -> 标准 TestCase -> 41 项端到端冒烟 -> 安全自查。
# 用法：在项目根目录执行  powershell -ExecutionPolicy Bypass -File scripts\check_all.ps1
# 任一步失败立即终止并返回非零退出码，可直接接入 CI / 提交前钩子。

$ErrorActionPreference = "Stop"
$proj = Split-Path -Parent $PSScriptRoot
Set-Location $proj

$py = Join-Path $proj "venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    # 不退回系统 python：本机 PATH 上的 python 没有 Django，回退只会得到误导性的 ModuleNotFoundError
    throw "未找到项目虚拟环境 venv\Scripts\python.exe，请先执行：py -3.9 -m venv venv; .\venv\Scripts\python.exe -m pip install -r requirements.txt"
}
Write-Host "使用解释器：$py" -ForegroundColor Cyan
$env:DJANGO_SETTINGS_MODULE = "campus.settings_test"

function Invoke-Step($title, [scriptblock]$block) {
    Write-Host "`n========== $title ==========" -ForegroundColor Yellow
    & $block
    if ($LASTEXITCODE -ne 0) {
        Write-Host "`n[失败] $title 未通过（exit $LASTEXITCODE），质量门槛中断。" -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Invoke-Step "1/4 Django 系统检查 manage.py check" {
    & $py manage.py check
}

Invoke-Step "2/4 标准测试套件 manage.py test app01" {
    & $py manage.py test app01 -v 1
}

Invoke-Step "3/4 端到端冒烟 scripts/smoke.py（41 项）" {
    & $py scripts\smoke.py
}

Invoke-Step "4/4 安全自查 scripts/security_check.py" {
    & $py scripts\security_check.py
}

Write-Host "`n✅ 全部质量门槛通过：check + test + smoke + security" -ForegroundColor Green
exit 0
