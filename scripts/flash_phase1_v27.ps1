<#
.SYNOPSIS
  Flash Linux 6.12.38 v27 (DSU / Unsigned GSI + Fenrir LK AVB-Free First-Stage fstab Fix)
  to Infinix Note 40 Pro+ 5G (X6851B, stock XOS 15).

.DESCRIPTION
  Flashes ONLY vendor_boot_a by default when upgrading from v26, or all 4 Linux 6.12 kernel
  partitions on slot _a with -AllFour (fastboot mode):
    - vendor_boot_a : vendor_boot_612_v27_ofox.img       (OrangeFox R12.0-15 + 6.12 modules + AVB-free erofs/ext4 first-stage fstab for DSU/GSI & Fenrir LK)
    - boot_a        : boot_612_v26_r40_newbies_ksun.img  (unchanged from v26 — GKI r40 Nov 2026 ASB + Newbies-kernel + KernelSU-Next)
    - dtbo_a        : dtbo_612_v25.img                   (unchanged from v25 — Elliptic Ultrasound Proximity + Halo + Smart PA + keypad)
    - vendor_dlkm_a : vendor_dlkm_612_v24.img            (unchanged from v24 — PowerVR + GPUEB + VENC/VDEC + drm_a12_compat)

  Untouched: lk_a (including Fenrir LK), tee_a, scp_a, vcp_a, gpueb_a, preloader, vbmeta*, system_a, vendor_a, userdata.
#>
param(
    [switch]$AllFour = $false,
    [switch]$SkipReboot = $false
)

$ErrorActionPreference = 'Stop'
$Base = Split-Path -Parent $PSScriptRoot

$Images = @(
    @{ Part = 'vendor_boot_a'; Path = Join-Path $Base 'builds\phase1_stock612_v27\vendor_boot_612_v27_ofox.img'; Sha256 = '2b040425a6439545bac292aaef6a4fa38701c182e7d571f758bd98745296c61b' }
)
if ($AllFour) {
    $Images = @(
        @{ Part = 'boot_a';        Path = Join-Path $Base 'builds\phase1_stock612_v26\boot_612_v26_r40_newbies_ksun.img'; Sha256 = '407929db095dfcad1c9238a710fcb12ad66eea6af74cb30d263a803f969c9fa5' },
        @{ Part = 'vendor_boot_a'; Path = Join-Path $Base 'builds\phase1_stock612_v27\vendor_boot_612_v27_ofox.img';      Sha256 = '2b040425a6439545bac292aaef6a4fa38701c182e7d571f758bd98745296c61b' },
        @{ Part = 'dtbo_a';        Path = Join-Path $Base 'builds\phase1_stock612_v25\dtbo_612_v25.img';                  Sha256 = '612ccc4674bd2195b149219a39354dc250736fe6c145565c707fd4a4cf0650cf' },
        @{ Part = 'vendor_dlkm_a'; Path = Join-Path $Base 'builds\phase1_stock612_v24\vendor_dlkm_612_v24.img';           Sha256 = '7505d9a04c4428e1229b1d6ba33553d0fe0d3456b0fc2cdb08594e4247904fa0' }
    )
}

Write-Host '=== 1. Verifying local v27 image SHA-256 checksums ===' -ForegroundColor Cyan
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
