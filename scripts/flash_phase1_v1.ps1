<#
.SYNOPSIS
  Flashes Phase 1 v1 Linux 6.12.38 test images onto Infinix X6851B (slot _a).
.DESCRIPTION
  Verifies SHA-256 of all 4 Phase 1 v1 images, checks that the device is in fastbootd
  (required to resize and flash logical partition vendor_dlkm_a), flashes ONLY:
    - vendor_dlkm_a (resized to 26,669,056 bytes)
    - boot_a
    - vendor_boot_a
    - dtbo_a
  Leaves lk_a (patched LK), vbmeta*, vendor_a, system_a, userdata, and co-processor
  firmwares completely untouched for Test Boot #1.
#>
param(
    [switch]$SkipRebootToFastbootd,
    [switch]$NoAutoReboot
)

$ErrorActionPreference = 'Stop'
$Base = "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port"
$BuildDir = Join-Path $Base "builds\phase1_stock612_v1"
$ManifestPath = Join-Path $BuildDir "build_manifest.json"

if (-not (Test-Path $ManifestPath)) {
    throw "Build manifest not found at $ManifestPath. Run scripts\build_phase1_v1.py first."
}

$manifest = Get-Content $ManifestPath -Raw | ConvertFrom-Json

Write-Host "=== 1. Verifying Phase 1 v1 Image Checksums ===" -ForegroundColor Cyan
foreach ($f in $manifest.files) {
    $fp = Join-Path $BuildDir $f.name
    if (-not (Test-Path $fp)) { throw "Missing artifact: $fp" }
    $hash = (Get-FileHash -Path $fp -Algorithm SHA256).Hash.ToLower()
    if ($hash -ne $f.sha256.ToLower()) {
        throw "SHA-256 mismatch for $($f.name)! Expected $($f.sha256), got $hash"
    }
    Write-Host "  [OK] $($f.name) ($($f.size) bytes)" -ForegroundColor Green
}

Write-Host "`n=== 2. Checking Device Mode (fastbootd required for vendor_dlkm_a) ===" -ForegroundColor Cyan
function Test-Fastbootd {
    $ErrorActionPreference = 'Continue'
    $devs = (& fastboot devices 2>&1 | Out-String).Trim()
    if (-not $devs) { return $false }
    $out = (& fastboot getvar is-userspace 2>&1 | Out-String)
    return ($out -match "is-userspace:\s*yes")
}

if (-not (Test-Fastbootd)) {
    if (-not $SkipRebootToFastbootd) {
        $adbOut = (& adb devices 2>&1 | Out-String)
        if ($adbOut -match "\t(device|recovery)") {
            Write-Host "Device detected in ADB/Recovery. Rebooting to fastbootd (adb reboot fastboot)..." -ForegroundColor Yellow
            & adb reboot fastboot
            Write-Host "Waiting for fastbootd..." -ForegroundColor Yellow
            Start-Sleep -Seconds 6
            for ($i = 0; $i -lt 30; $i++) {
                if (Test-Fastbootd) { break }
                Start-Sleep -Seconds 2
            }
        }
    }
}

if (-not (Test-Fastbootd)) {
    Write-Host "`nDevice is NOT in fastbootd (userspace fastboot)." -ForegroundColor Red
    Write-Host "Please enter fastbootd via one of:" -ForegroundColor Yellow
    Write-Host "  1. adb reboot fastboot"
    Write-Host "  2. In OrangeFox Recovery -> Reboot -> Fastboot"
    Write-Host "  3. From bootloader fastboot -> fastboot reboot fastboot"
    Write-Host "Then re-run this script." -ForegroundColor Yellow
    exit 1
}

$ErrorActionPreference = 'Continue'
$slotOut = (& fastboot getvar current-slot 2>&1 | Out-String)
$ErrorActionPreference = 'Stop'
Write-Host "Connected in fastbootd. Current slot info:`n$($slotOut.Trim())" -ForegroundColor Green

$resizeBytes = $manifest.vendor_dlkm_resize_bytes
Write-Host "`n=== 3. Resizing and Flashing Phase 1 v1 Images (slot _a) ===" -ForegroundColor Cyan
$ErrorActionPreference = 'Continue'

Write-Host "-> fastboot resize-logical-partition vendor_dlkm_a $resizeBytes"
& fastboot resize-logical-partition vendor_dlkm_a $resizeBytes
if ($LASTEXITCODE -ne 0) { throw "Failed to resize vendor_dlkm_a" }

Write-Host "-> fastboot flash vendor_dlkm_a vendor_dlkm_612_v1.img"
& fastboot flash vendor_dlkm_a (Join-Path $BuildDir "vendor_dlkm_612_v1.img")
if ($LASTEXITCODE -ne 0) { throw "Failed to flash vendor_dlkm_a" }

Write-Host "-> fastboot flash boot_a boot_612_v1.img"
& fastboot flash boot_a (Join-Path $BuildDir "boot_612_v1.img")
if ($LASTEXITCODE -ne 0) { throw "Failed to flash boot_a" }

Write-Host "-> fastboot flash vendor_boot_a vendor_boot_612_v1.img"
& fastboot flash vendor_boot_a (Join-Path $BuildDir "vendor_boot_612_v1.img")
if ($LASTEXITCODE -ne 0) { throw "Failed to flash vendor_boot_a" }

Write-Host "-> fastboot flash dtbo_a dtbo_612_v1.img"
& fastboot flash dtbo_a (Join-Path $BuildDir "dtbo_612_v1.img")
if ($LASTEXITCODE -ne 0) { throw "Failed to flash dtbo_a" }

Write-Host "`nAll 4 Phase 1 v1 images flashed cleanly!" -ForegroundColor Green
if (-not $NoAutoReboot) {
    Write-Host "Rebooting device into Linux 6.12.38 test boot..." -ForegroundColor Cyan
    & fastboot reboot
    Write-Host "Wait ~30-60s and run: .\scripts\capture_boot_logs.ps1" -ForegroundColor Yellow
    Write-Host "If it bootloops, hold Vol+ or Vol- to enter Recovery/Fastboot, flash OrangeFox if needed, and grab pstore!" -ForegroundColor Yellow
}
