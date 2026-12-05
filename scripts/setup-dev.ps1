param(
    [string]$Python = "python",
    [switch]$Recreate
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root ".venv"
$venvPython = Join-Path $venv "Scripts\python.exe"

if ($Recreate -and (Test-Path $venv)) {
    Write-Host ">>> 删除旧虚拟环境 $venv" -ForegroundColor Yellow
    Remove-Item -Recurse -Force $venv
}
if (-not (Test-Path $venvPython)) {
    Write-Host ">>> 创建虚拟环境" -ForegroundColor Cyan
    & $Python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "创建虚拟环境失败" }
}

Write-Host ">>> 安装依赖（清华镜像）" -ForegroundColor Cyan
& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install --index-url https://pypi.tuna.tsinghua.edu.cn/simple --timeout 120 --retries 5 -r (Join-Path $root "requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { throw "依赖安装失败" }

Write-Host ">>> 生成图标" -ForegroundColor Cyan
& $venvPython (Join-Path $root "scripts\make_icon.py")

Write-Host ">>> 运行测试" -ForegroundColor Cyan
& $venvPython -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "测试失败" }

Write-Host ">>> 环境就绪。启动: .venv\Scripts\python.exe run_dev.py" -ForegroundColor Green
