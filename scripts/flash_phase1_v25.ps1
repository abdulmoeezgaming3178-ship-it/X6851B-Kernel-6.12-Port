#Requires -Version 5.1
<#
.SYNOPSIS
  Flashes the verified Linux 6.12.38 (v25) 100%-hardware-parity partition set onto
  Infinix Note 40 Pro+ 5G (X6851B / MT6855) via fastbootd.

  Unmodified partitions (NEVER touched):
    lk_a/b, tee_a, scp_a, vcp_a, gpueb_a, preloader, vbmeta*, vendor_a, system_a, userdata.
#>
$ErrorActionPreference = 'Stop'

$Base = 'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
$Files = @(
    @{ Part = 'boot_a';        Path = "$Base\builds\phase1_stock612_v18\boot_612_v18_ksun.img";      Sha = '572ab4d30be0f486d1106a905fa1a0d2129708560df0f8d4284f14160e8b2cde' }
    @{ Part = 'vendor_boot_a'; Path = "$Base\builds\phase1_stock612_v17\vendor_boot_612_v17.img";    Sha = 'b4726be24d60d86a39e8be05f00fed61b5b9d967de8659e9ba712261ec784cd5' }
    @{ Part = 'dtbo_a';        Path = "$Base\builds\phase1_stock612_v25\dtbo_612_v25.img";           Sha = '612ccc4674bd2195b149219a39354dc250736fe6c145565c707fd4a4cf0650cf' }
    @{ Part = 'vendor_dlkm_a'; Path = "$Base\builds\phase1_stock612_v24\vendor_dlkm_612_v24.img";    Sha = '7505d9a04c4428e1229b1d6ba33553d0fe0d3456b0fc2cdb08594e4247904fa0' }
)

Write-Host '=== 1. Verifying v25 partition images ===' -ForegroundColor Cyan
foreach ($f in $Files) {
    if (-not (Test-Path $f.Path)) { throw "Missing image: $($f.Path)" }
    $hash = (Get-FileHash -Algorithm SHA256 $f.Path).Hash.ToLower()
    $size = (Get-Item $f.Path).Length
    if ($f.Sha -and $hash -ne $f.Sha) {
        throw "SHA-256 mismatch on $($f.Path): got $hash, expected $($f.Sha)"
    }
    Write-Host ("  [OK] {0,-14} {1,10:N0} B  sha256={2}" -f $f.Part, $size, $hash.Substring(0,16))
}

Write-Host "`nEnsure device is in fastbootd (userspace fastboot) before continuing." -ForegroundColor Yellow
$confirm = Read-Host 'Type FLASH to flash boot_a, vendor_boot_a, dtbo_a, and vendor_dlkm_a'
if ($confirm -ne 'FLASH') { throw 'Aborted by user.' }

$isUserspace = (& fastboot getvar is-userspace 2>&1) -join ' '
if ($isUserspace -notmatch 'yes') {
    throw "Device is not in fastbootd (is-userspace != yes). Run 'adb reboot fastboot' first."
}

Write-Host "`n=== 2. Resizing vendor_dlkm_a (if needed) and flashing ===" -ForegroundColor Cyan
& fastboot resize-logical-partition vendor_dlkm_a 26669056
foreach ($f in $Files) {
    Write-Host "Flashing $($f.Part)..." -ForegroundColor Green
    & fastboot flash $f.Part $f.Path
    if ($LASTEXITCODE -ne 0) { throw "fastboot flash $($f.Part) failed!" }
}

Write-Host "`n=== 3. All 4 partitions flashed cleanly! Rebooting... ===" -ForegroundColor Green
& fastboot reboot
