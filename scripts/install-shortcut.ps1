param(
    [ValidateSet("auto", "exe", "dev")]
    [string]$Target = "auto",
    [switch]$StartMenu,
    [string]$Name = "S截图"
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$distExe = Join-Path $root "dist\SShot\SShot.exe"
$oneFileExe = Join-Path $root "dist\SShot.exe"
$devPython = Join-Path $root ".venv\Scripts\pythonw.exe"
$devEntry = Join-Path $root "SShot.pyw"
$icon = Join-Path $root "assets\app.ico"

if ($Target -eq "auto") {
    if (Test-Path $distExe) { $Target = "exe" }
    elseif (Test-Path $oneFileExe) { $Target = "exe" }
    else { $Target = "dev" }
}

if ($Target -eq "exe") {
    if (Test-Path $oneFileExe) { $exe = $oneFileExe }
    elseif (Test-Path $distExe) { $exe = $distExe }
    else { throw "未找到构建产物。先执行 scripts\build.ps1，或使用 -Target dev。" }
    $targetPath = $exe
    $arguments = ""
    $workingDir = Split-Path -Parent $exe
} else {
    if (-not (Test-Path $devPython)) { throw "未找到 $devPython。请先创建 .venv。" }
    if (-not (Test-Path $devEntry)) { throw "未找到 $devEntry。" }
    $targetPath = $devPython
    $arguments = "`"$devEntry`""
    $workingDir = $root
}

if (-not (Test-Path $icon)) { throw "未找到图标 $icon。" }

$shell = New-Object -ComObject WScript.Shell
$locations = @([Environment]::GetFolderPath("Desktop"))
if ($StartMenu) {
    $locations += (Join-Path ([Environment]::GetFolderPath("Programs")) $Name)
    New-Item -ItemType Directory -Force -Path $locations[-1] | Out-Null
}

foreach ($dir in $locations) {
    $linkPath = Join-Path $dir "$Name.lnk"
    $shortcut = $shell.CreateShortcut($linkPath)
    $shortcut.TargetPath = $targetPath
    $shortcut.Arguments = $arguments
    $shortcut.WorkingDirectory = $workingDir
    $shortcut.IconLocation = "$icon,0"
    $shortcut.Description = "S截图 · Alt+A 全局截图，微信运行时自动让出"
    $shortcut.WindowStyle = 1
    $shortcut.Save()
    Write-Host "已创建: $linkPath" -ForegroundColor Green
    Write-Host "  目标: $targetPath $arguments"
}

Write-Host "提示：双击快捷方式启动；首次启动后托盘出现 S 图标。" -ForegroundColor Cyan
