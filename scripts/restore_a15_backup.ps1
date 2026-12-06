<#
.SYNOPSIS
  Restores the verified live XOS 15 (Linux 5.10) backup onto Infinix X6851B (slot _a).
.DESCRIPTION
  Verifies SHA-256 of backed-up partitions and flashes back:
    - boot_a.img (KernelSU 5.10)
    - vendor_boot_a.img (OrangeFox R12.0 + A15 5.10 modules)
    - dtbo_a.img
    - vendor_dlkm_a.img (resized back to original 14,217,216 bytes)
  Optional -RestoreFirmware restores backed-up co-processor partitions if ever modified.
#>
param(
    [switch]$BootOnly,
    [switch]$RestoreFirmware,
    [switch]$NoAutoReboot
)

$ErrorActionPreference = 'Stop'
$Base = "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port"
$BackupDir = Join-Path $Base "backups\live_a15_slot_a"
$PartDir = Join-Path $BackupDir "partitions"
$Manifest = Get-Content (Join-Path $BackupDir "backup_manifest.json") -Raw | ConvertFrom-Json

$HashLookup = @{}
foreach ($p in $Manifest.partitions) { $HashLookup[$p.file] = $p.sha256.ToLower() }

function Verify-BackupFile($fileName) {
    $fp = Join-Path $PartDir $fileName
    if (-not (Test-Path $fp)) { throw "Missing backup file: $fp" }
    $h = (Get-FileHash -Path $fp -Algorithm SHA256).Hash.ToLower()
    if ($HashLookup.ContainsKey($fileName) -and $h -ne $HashLookup[$fileName]) {
        throw "Backup SHA-256 mismatch for $fileName!"
    }
    Write-Host "  [OK] $fileName verified" -ForegroundColor Green
    return $fp
}

Write-Host "=== 1. Verifying Live A15 Backup Images ===" -ForegroundColor Cyan
$bootImg = Verify-BackupFile "boot_a.img"
$vbImg   = Verify-BackupFile "vendor_boot_a.img"
$dtboImg = Verify-BackupFile "dtbo_a.img"
$dlkmImg = Verify-BackupFile "vendor_dlkm_a.img"

Write-Host "`n=== 2. Checking Fastboot Connection ===" -ForegroundColor Cyan
$ErrorActionPreference = 'Continue'
$fbDevs = (& fastboot devices 2>&1 | Out-String).Trim()
if (-not $fbDevs) {
    throw "No fastboot device detected! Connect device in bootloader fastboot or fastbootd first."
}
$fbOut = (& fastboot getvar is-userspace 2>&1 | Out-String)
$isUserspace = ($fbOut -match "is-userspace:\s*yes")

Write-Host "-> Flashing boot_a, vendor_boot_a, dtbo_a..." -ForegroundColor Cyan
& fastboot flash boot_a $bootImg
if ($LASTEXITCODE -ne 0) { throw "Failed to flash boot_a" }
& fastboot flash vendor_boot_a $vbImg
if ($LASTEXITCODE -ne 0) { throw "Failed to flash vendor_boot_a" }
& fastboot flash dtbo_a $dtboImg
if ($LASTEXITCODE -ne 0) { throw "Failed to flash dtbo_a" }

if (-not $BootOnly) {
    if (-not $isUserspace) {
        Write-Host "`nDevice is in bootloader fastboot. Rebooting to fastbootd to restore logical vendor_dlkm_a..." -ForegroundColor Yellow
        & fastboot reboot fastboot
        Start-Sleep -Seconds 6
        for ($i = 0; $i -lt 30; $i++) {
            $d = (& fastboot devices 2>&1 | Out-String).Trim()
            if ($d) {
                $fbOut = (& fastboot getvar is-userspace 2>&1 | Out-String)
                if ($fbOut -match "is-userspace:\s*yes") { $isUserspace = $true; break }
            }
            Start-Sleep -Seconds 2
        }
    }
    if (-not $isUserspace) {
        throw "Could not reach fastbootd to restore vendor_dlkm_a! Boot OrangeFox -> Reboot -> Fastboot, then re-run."
    }
    Write-Host "-> Restoring vendor_dlkm_a to original 14,217,216 bytes..." -ForegroundColor Cyan
    & fastboot resize-logical-partition vendor_dlkm_a 14217216
    if ($LASTEXITCODE -ne 0) { throw "Failed to resize vendor_dlkm_a back to 14217216" }
    & fastboot flash vendor_dlkm_a $dlkmImg
    if ($LASTEXITCODE -ne 0) { throw "Failed to flash vendor_dlkm_a" }
}

if ($RestoreFirmware) {
    Write-Host "`n-> Restoring co-processor firmware partitions (_a)..." -ForegroundColor Yellow
    foreach ($fw in @('gpueb_a','sspm_a','scp_a','mcupm_a','dpm_a','vcp_a','spmfw_a','pi_img_a')) {
        $fwp = Verify-BackupFile "$fw.img"
        & fastboot flash $fw $fwp
        if ($LASTEXITCODE -ne 0) { throw "Failed to flash $fw" }
    }
}

Write-Host "`nXOS 15 backup restored cleanly!" -ForegroundColor Green
if (-not $NoAutoReboot) {
    & fastboot reboot
}
