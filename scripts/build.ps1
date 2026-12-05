param(
    [switch]$OneFile,
    [switch]$NoClean
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$icon = Join-Path $root "assets\app.ico"
$entry = Join-Path $root "SShot.pyw"
$assets = Join-Path $root "assets"

if (-not (Test-Path $python)) {
    throw "未找到虚拟环境: $python。请先执行 scripts\setup-dev.ps1 或按 README 安装依赖。"
}
if (-not (Test-Path $icon)) {
    throw "未找到图标: $icon。请先执行 .venv\Scripts\python.exe scripts\make_icon.py。"
}

$work = Join-Path $root "build\pyinstaller"
$dist = Join-Path $root "dist"
$spec = Join-Path $root "build"

$pyArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--windowed",
    "--name", "SShot",
    "--icon", $icon,
    "--add-data", "$assets;assets",
    "--paths", (Join-Path $root "src"),
    "--distpath", $dist,
    "--workpath", $work,
    "--specpath", $spec
)
if (-not $NoClean) { $pyArgs += "--clean" }
if ($OneFile) { $pyArgs += "--onefile" }
$pyArgs += $entry

Write-Host ">>> PyInstaller $($pyArgs -join ' ')" -ForegroundColor Cyan
& $python @pyArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 失败，退出码 $LASTEXITCODE" }

if ($OneFile) {
    $exe = Join-Path $dist "SShot.exe"
} else {
    $exe = Join-Path $dist "SShot\SShot.exe"
}
if (-not (Test-Path $exe)) { throw "构建结束但未找到产物: $exe" }

$size = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host ">>> 构建成功: $exe ($size MB)" -ForegroundColor Green
Write-Host ">>> 下一步: powershell -ExecutionPolicy Bypass -File scripts\install-shortcut.ps1 -Target exe"
