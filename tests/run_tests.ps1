# Runs the tigr_image tests from a clean checkout, with tigr_deflate, tigr_checksums and tigr_bytesutil
# checked out next to this repository. The checks use Python (NumPy, Pillow, tifffile, imagecodecs) and Go.
#   powershell -NoProfile -ExecutionPolicy Bypass -File tests\run_tests.ps1 [-Daomai <daomai.exe>] [-Python <python.exe>]
# tests/pixels_roundtrip.tg also needs tigr_pixels and is skipped when that checkout is missing.
param([string]$Daomai = 'daomai', [string]$Python = '')
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$modules = 'numpy, PIL, tifffile, imagecodecs'
$packages = 'numpy Pillow tifffile imagecodecs'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# The oracles are Python. Without -Python, take the first interpreter that has the packages.
$candidates = @($Python)
if (-not $Python) {
    $candidates = @('python', 'python3') + @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
}
$Python = $null
foreach ($c in $candidates) {
    try { & $c -c "import $modules" 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $Python = $c; break } } catch { }
}
if (-not $Python) { Write-Host "FAILED: no Python with these modules: $modules (install $packages, or pass -Python <python.exe>)"; exit 1 }

$work = Join-Path ([IO.Path]::GetTempPath()) ('tigr-test-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force $work | Out-Null
$fail = 0
function Step([string]$name, [scriptblock]$body) {
    Write-Host "== $name"
    $global:LASTEXITCODE = 0
    & $body
    if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $name (exit $LASTEXITCODE)"; $script:fail++ }
}
function Build([string]$source, [string]$name, [string[]]$flags) {
    $exe = Join-Path $work "$name.exe"
    Step "build $name" { & $Daomai build $source @paths @flags -o $exe | Out-Host }
    return $exe
}

$siblings = Split-Path -Parent $root
$paths = @('--path', $root)
foreach ($dep in 'tigr_deflate', 'tigr_checksums', 'tigr_checksums\checksums', 'tigr_bytesutil') {
    $dir = Join-Path $siblings $dep
    if (-not (Test-Path $dir)) { Write-Host "FAILED: dependency not found: $dir"; exit 1 }
    $paths += '--path', $dir
}
$tests = Join-Path $root 'tests'

try {
    $rel = @('--release', '--strict')
    $gif = Build "$tests\gif_driver.tg" 'gif' $rel
    $gifEncode = Build "$tests\gif_encode_driver.tg" 'gif-encode' $rel
    $tiff = Build "$tests\tiff_driver.tg" 'tiff' $rel
    Step 'check_gif' { & $Python -B tests/check_gif.py $gif --work $work }
    Step 'check_gif_encode' { & $Python -B tests/check_gif_encode.py $gifEncode $gif --work $work }
    Step 'check_tiff' { & $Python -B tests/check_tiff.py $tiff --work $work }

    $encoder = Build "$tests\png_encode.tg" 'png-encode' @('--release')
    $enc = Join-Path $work 'enc'
    New-Item -ItemType Directory -Force $enc | Out-Null
    Step 'encode_fixture' { & $Python -B tests/encode_fixture.py "$enc\manifest.txt" }
    Step 'png_encode' { Push-Location $enc; & $encoder manifest.txt; Pop-Location }
    Step 'encode_fixture --verify' { & $Python -B tests/encode_fixture.py "$enc\manifest.txt" --verify $enc "$enc\decoded.txt" }
    Step 'Go decodes the encoded PNG16' { go run tests/png16_reference.go "$enc\decoded.txt" 70 }

    $modes = Build "$tests\png_modes.tg" 'png-modes' @('--release')
    $apng = Build "$tests\apng_cases.tg" 'apng-cases' @('--release')
    $tiny = Build "$tests\verify_tiny.tg" 'verify-tiny' @('--release')
    $ref = Join-Path $work 'ref'
    $apngDir = Join-Path $work 'apng'
    New-Item -ItemType Directory -Force $ref, $apngDir | Out-Null
    Step 'reference_png' { & $Python -B tests/reference_png.py "$ref\reference.txt" }
    Step 'Go checks the PNG16 references' { go run tests/png16_reference.go "$ref\reference.txt" }
    Step 'png_modes' { & $modes "$ref\reference.txt" }
    Step 'verify_tiny' { Push-Location $ref; & $tiny; Pop-Location }
    Step 'reference_apng' { & $Python -B tests/reference_apng.py $apngDir }
    Step 'apng_cases' { & $apng "$apngDir\reference.txt" }

    $pixels = Join-Path $siblings 'tigr_pixels'
    if (Test-Path $pixels) {
        $paths += '--path', $pixels
        $round = Build "$tests\pixels_roundtrip.tg" 'pixels-roundtrip' @('--release')
        Step 'pixels_roundtrip' { & $round }
    } else {
        Write-Host "SKIP pixels_roundtrip: $pixels not found"
    }
} finally {
    Set-Location $root
    Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
}
if ($fail) { Write-Host "$fail step(s) failed"; exit 1 }
Write-Host 'tigr_image: all tests passed'
exit 0
