# -*- coding: utf-8 -*-
# 覆盖率报告（对应附录B-6）：coverage run 标准测试 -> 终端覆盖率报告 -> HTML 报告（htmlcov/）
# 用法：在项目根目录执行  powershell -ExecutionPolicy Bypass -File scripts\coverage.ps1
# 前置：venv 内已安装 coverage（python -m pip install coverage，或 pip install -r requirements-dev.txt）
$ErrorActionPreference = "Stop"
$proj = Split-Path -Parent $PSScriptRoot
Set-Location $proj

$py = Join-Path $proj "venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$env:DJANGO_SETTINGS_MODULE = "campus.settings_test"

Write-Host "使用解释器：$py" -ForegroundColor Cyan

# 1) 跑标准 TestCase 并采集覆盖率（独立测试库，不影响演示数据）
& $py -m coverage run --rcfile=.coveragerc manage.py test app01 -v 1
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# 2) 终端汇总报告（含未覆盖行号）
& $py -m coverage report --rcfile=.coveragerc

# 3) 生成可在浏览器查看的 HTML 报告
& $py -m coverage html --rcfile=.coveragerc
Write-Host "`nHTML 覆盖率报告已生成：$proj\htmlcov\index.html" -ForegroundColor Green
