<#
.SYNOPSIS
  Flash Linux 6.12.38 v26 ("Newbies-kernel" GKI r40 Nov 2026 ASB + OrangeFox R12.0-15)
  to Infinix Note 40 Pro+ 5G (X6851B, stock XOS 15).

.DESCRIPTION
  Flashes ONLY the 4 Linux 6.12 kernel partitions on slot _a (fastboot mode):
    - boot_a        : boot_612_v26_r40_newbies_ksun.img  (Official Google GKI r40 Nov 2026 ASB + Newbies-kernel + KernelSU-Next)
    - vendor_boot_a : vendor_boot_612_v26_ofox.img       (OrangeFox R12.0-15 Recovery on Linux 6.12 + 231 6.12 modules + dtb_v17)
    - dtbo_a        : dtbo_612_v25.img                   (unchanged from v25 — Elliptic Ultrasound Proximity + Halo + Smart PA + keypad)
    - vendor_dlkm_a : vendor_dlkm_612_v24.img            (unchanged from v24 — PowerVR + GPUEB + VENC/VDEC + drm_a12_compat)

  NOTE: If already on v25, ONLY boot_a and vendor_boot_a changed!
  Untouched: lk_a, tee_a, scp_a, vcp_a, gpueb_a, preloader, vbmeta*, system_a, vendor_a, userdata.
#>
param(
    [switch]$AllFour = $false,
    [switch]$SkipReboot = $false
)

$ErrorActionPreference = 'Stop'
$Base = Split-Path -Parent $PSScriptRoot

$Images = @(
    @{ Part = 'boot_a';        Path = Join-Path $Base 'builds\phase1_stock612_v26\boot_612_v26_r40_newbies_ksun.img'; Sha256 = '8d728910da1c01e937295ffb4716de96da1e25c1e864bac64f1ca3a163932af5' },
    @{ Part = 'vendor_boot_a'; Path = Join-Path $Base 'builds\phase1_stock612_v26\vendor_boot_612_v26_ofox.img';      Sha256 = 'e69f3ec91eb5719da3c9d4e7c34a5a4a46b04c1b3327208b95786e2307d2f7e4' }
)
if ($AllFour) {
    $Images += @(
        @{ Part = 'dtbo_a';        Path = Join-Path $Base 'builds\phase1_stock612_v25\dtbo_612_v25.img';        Sha256 = '612ccc4674bd2195b149219a39354dc250736fe6c145565c707fd4a4cf0650cf' },
        @{ Part = 'vendor_dlkm_a'; Path = Join-Path $Base 'builds\phase1_stock612_v24\vendor_dlkm_612_v24.img'; Sha256 = '7505d9a04c4428e1229b1d6ba33553d0fe0d3456b0fc2cdb08594e4247904fa0' }
    )
}

Write-Host '=== 1. Verifying local v26 image SHA-256 checksums ===' -ForegroundColor Cyan
foreach ($img in $Images) {
    if (-not (Test-Path $img.Path)) { throw "Missing image: $($img.Path)" }
    $actual = (Get-FileHash -Algorithm SHA256 $img.Path).Hash.ToLower()
    if ($actual -ne $img.Sha256) {
        throw "SHA-256 mismatch for $($img.Part): expected $($img.Sha256), got $actual"
    }
    Write-Host "  [OK] $($img.Part) -> $(Split-Path -Leaf $img.Path) ($actual)" -ForegroundColor Green
}

Write-Host "`n=== 2. Checking fastboot device ===" -ForegroundColor Cyan
$fb = fastboot devices
if (-not $fb) { throw 'No fastboot device detected. Boot into fastboot/fastbootd first.' }
Write-Host $fb

foreach ($img in $Images) {
    if ($img.Part -eq 'vendor_dlkm_a') {
        Write-Host "`nNote: vendor_dlkm_a is a logical partition inside super (flash in fastbootd or via root dd)." -ForegroundColor Yellow
    }
    Write-Host "`nFlashing $($img.Part)..." -ForegroundColor Cyan
    fastboot flash $img.Part $img.Path
    if ($LASTEXITCODE -ne 0) { throw "fastboot flash $($img.Part) failed!" }
}

if (-not $SkipReboot) {
    Write-Host "`nRebooting..." -ForegroundColor Green
    fastboot reboot
}
