# 构建 Windows 目录版应用与 Inno Setup 安装包。
# 需要先安装 Inno Setup 6：https://jrsoftware.org/isdl.php
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

$Version = if ($env:VERSION) { $env:VERSION } else { "1.1.0" }
$env:VERSION = $Version
$AppName = "TodoToday"
$Dist = "dist"

$Python = ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }

& $Python -m pip install -q -r packaging\requirements-build.txt
& $Python packaging\verify_icons.py
if ($LASTEXITCODE -ne 0) { throw "图标资源校验失败（exit $LASTEXITCODE）" }

Remove-Item -Recurse -Force build, $Dist -ErrorAction SilentlyContinue
& $Python -m PyInstaller --noconfirm --clean packaging\TodoToday.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller 失败（exit $LASTEXITCODE）" }

$Exe = Join-Path $Dist "$AppName\$AppName.exe"
if (-not (Test-Path $Exe)) { throw "未找到打包后的 exe: $Exe" }

& $Python packaging\smoke_test.py $Exe
if ($LASTEXITCODE -ne 0) { throw "打包后 smoke-test 失败（exit $LASTEXITCODE）" }

$AppBytes = (Get-ChildItem -Path (Join-Path $Dist $AppName) -Recurse -File |
  Measure-Object -Property Length -Sum).Sum
if ($AppBytes -gt 60MB) { throw "APP 大小 $([math]::Round($AppBytes / 1MB, 1)) MiB 超过 60 MiB" }
Write-Host ("APP size: {0:N1} MiB" -f ($AppBytes / 1MB))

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
