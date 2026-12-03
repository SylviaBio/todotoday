# 构建 Windows 目录版应用与 Inno Setup 安装包。
# 需要先安装 Inno Setup 6：https://jrsoftware.org/isdl.php
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$Version = if ($env:VERSION) { $env:VERSION } else { "1.0.0" }
$AppName = "TodoToday"
$Dist = "dist"

$Python = ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }

& $Python -m pip install -q -r packaging\requirements-build.txt

Remove-Item -Recurse -Force build, $Dist -ErrorAction SilentlyContinue
& $Python -m PyInstaller --noconfirm --clean --windowed --name $AppName --collect-submodules todotoday main.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 失败（exit $LASTEXITCODE）" }

$IsccCandidates = @(
  "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
  "$env:ProgramFiles\Inno Setup 6\ISCC.exe"
)
$Iscc = $IsccCandidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $Iscc) {
  throw "未找到 Inno Setup 6 的 ISCC.exe，请先安装 Inno Setup 6。"
}

& $Iscc "packaging\todotoday.iss"
if ($LASTEXITCODE -ne 0) { throw "Inno Setup 编译失败（exit $LASTEXITCODE）" }
Write-Host "Installer: $Dist\$AppName-$Version-windows-x64-setup.exe"
