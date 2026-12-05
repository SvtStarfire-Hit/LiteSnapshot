param(
    [string]$Version = "0.1.0",
    [switch]$SkipBuild
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$dist = Join-Path $root "dist\SShot"
$release = Join-Path $root "release"
$name = "SShot-$Version-win64"

if (-not $SkipBuild) {
    & (Join-Path $PSScriptRoot "build.ps1")
    if ($LASTEXITCODE -ne 0) { throw "构建失败" }
}
if (-not (Test-Path (Join-Path $dist "SShot.exe"))) {
    throw "未找到 $dist\SShot.exe，请先构建。"
}

New-Item -ItemType Directory -Force -Path $release | Out-Null
$staging = Join-Path $release $name
if (Test-Path $staging) { Remove-Item -Recurse -Force $staging }
Copy-Item -Recurse $dist $staging

$readme = Join-Path $root "README.md"
if (Test-Path $readme) { Copy-Item $readme (Join-Path $staging "README.md") }

$zip = Join-Path $release "$name.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path (Join-Path $staging "*") -DestinationPath $zip -CompressionLevel Optimal

$hash = (Get-FileHash -Algorithm SHA256 $zip).Hash
$hashFile = Join-Path $release "$name.sha256.txt"
"$hash  $name.zip" | Set-Content -Encoding ASCII $hashFile

$size = [math]::Round((Get-Item $zip).Length / 1MB, 1)
Write-Host ">>> 发布包: $zip ($size MB)" -ForegroundColor Green
Write-Host ">>> SHA256: $hash"
Write-Host ">>> 校验文件: $hashFile"
