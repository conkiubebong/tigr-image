# Builds and runs tests/bench_image.tg natively, then prints the Pillow / OpenCV reference.
# Needs tigr_deflate, tigr_checksums and tigr_bytesutil next to this repository.
#   powershell -NoProfile -File tests\bench_image.ps1 [-Python <python.exe>]
param([string]$Daomai = 'daomai', [string]$Python = 'python')
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
New-Item -ItemType Directory -Force work | Out-Null
$siblings = Split-Path -Parent $root
$paths = @('--path', $root)
foreach ($dep in 'tigr_deflate', 'tigr_checksums', 'tigr_checksums\checksums', 'tigr_bytesutil') { $paths += '--path', (Join-Path $siblings $dep) }
& $Python tests\bench_ref.py
& $Daomai build tests/bench_image.tg @paths --release -o work/bench_image.exe | Out-Host
& .\work\bench_image.exe | Select-Object -Last 10