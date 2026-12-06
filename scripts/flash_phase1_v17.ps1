param(
    [switch]$SkipBoot,
    [switch]$NoReboot
)

$ErrorActionPreference = "Stop"

$V8Dir  = "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\builds\phase1_stock612_v8"
$V17Dir = "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\builds\phase1_stock612_v17"
$AnalysisDir = "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\analysis"

$BootImg       = Join-Path $V8Dir  "boot_612_v1.img"
$VendorBootImg = Join-Path $V17Dir "vendor_boot_612_v17.img"
$DtboImg       = Join-Path $V17Dir "dtbo_612_v17.img"
$VendorDlkmImg = Join-Path $V17Dir "vendor_dlkm_612_v17.img"

if ($SkipBoot) {
    $Targets = @(
        @{ Name = "vendor_boot_a"; Local = $VendorBootImg; Remote = "/tmp/vendor_boot_612_v17.img"; Dev = "/dev/block/by-name/vendor_boot_a";  SetRW = $false },
        @{ Name = "dtbo_a";        Local = $DtboImg;       Remote = "/tmp/dtbo_612_v17.img";        Dev = "/dev/block/by-name/dtbo_a";         SetRW = $false },
        @{ Name = "vendor_dlkm_a"; Local = $VendorDlkmImg; Remote = "/tmp/vendor_dlkm_612_v17.img"; Dev = "/dev/block/mapper/vendor_dlkm_a";   SetRW = $true  }
    )
} else {
    $Targets = @(
        @{ Name = "boot_a";        Local = $BootImg;       Remote = "/tmp/boot_612_v1.img";         Dev = "/dev/block/by-name/boot_a";         SetRW = $false },
        @{ Name = "vendor_boot_a"; Local = $VendorBootImg; Remote = "/tmp/vendor_boot_612_v17.img"; Dev = "/dev/block/by-name/vendor_boot_a";  SetRW = $false },
        @{ Name = "dtbo_a";        Local = $DtboImg;       Remote = "/tmp/dtbo_612_v17.img";        Dev = "/dev/block/by-name/dtbo_a";         SetRW = $false },
        @{ Name = "vendor_dlkm_a"; Local = $VendorDlkmImg; Remote = "/tmp/vendor_dlkm_612_v17.img"; Dev = "/dev/block/mapper/vendor_dlkm_a";   SetRW = $true  }
    )
}

Write-Host "=== 0. Grabbing read-only ccci_mdinit binary for modem analysis (if accessible) ==="
$MdinitLocal = Join-Path $AnalysisDir "ccci_mdinit"
if (-not (Test-Path $MdinitLocal)) {
    try {
        adb shell "mkdir -p /tmp/v_ro && mount -o ro /dev/block/mapper/vendor_a /tmp/v_ro 2>/dev/null; cp /tmp/v_ro/bin/ccci_mdinit /tmp/ccci_mdinit 2>/dev/null || cp /vendor/bin/ccci_mdinit /tmp/ccci_mdinit 2>/dev/null; umount /tmp/v_ro 2>/dev/null; rmdir /tmp/v_ro 2>/dev/null; ls -l /tmp/ccci_mdinit 2>/dev/null || true"
        adb pull /tmp/ccci_mdinit $MdinitLocal 2>$null
        adb shell "rm -f /tmp/ccci_mdinit" 2>$null
        if (Test-Path $MdinitLocal) {
            Write-Host "Pulled ccci_mdinit -> $MdinitLocal"
        }
    } catch {
        Write-Host "Skipped ccci_mdinit pull (non-fatal): $_"
    }
}

Write-Host "=== 1. Clearing first 4 KB of expdb & unmounting vendor_dlkm ==="
adb shell "umount /vendor_dlkm 2>/dev/null; dd if=/dev/zero of=/dev/block/by-name/expdb bs=4096 count=1 conv=fsync"
if ($LASTEXITCODE -ne 0) { throw "Failed to clear expdb" }

foreach ($t in $Targets) {
    $sz = (Get-Item $t.Local).Length
    $expected = (Get-FileHash -Algorithm SHA256 $t.Local).Hash.ToLower()
    Write-Host "=== Flashing $($t.Name) ($sz bytes, expected sha256=$expected) ==="

    adb push $t.Local $t.Remote
    if ($LASTEXITCODE -ne 0) { throw "Failed to push $($t.Local)" }

    $rwCmd = if ($t.SetRW) { "blockdev --setrw $($t.Dev) && " } else { "" }
    $cmd = "${rwCmd}dd if=$($t.Remote) of=$($t.Dev) bs=1048576 conv=fsync && sync && head -c $sz $($t.Dev) | sha256sum && rm -f $($t.Remote)"
    $out = adb shell $cmd
    if ($LASTEXITCODE -ne 0) { throw "Failed to flash $($t.Name)" }
    Write-Host $out
    if ($out -notmatch $expected) {
        throw "SHA256 MISMATCH on $($t.Name)! Expected $expected, got: $out"
    }
    Write-Host "VERIFIED $($t.Name) OK!"
}

if (-not $NoReboot) {
    Write-Host "=== Verified OK! Rebooting to Linux 6.12.38 v17 ==="
    adb reboot
    Write-Host "DONE! Rebooting now..."
} else {
    Write-Host "=== Verified OK! (-NoReboot specified) ==="
}
