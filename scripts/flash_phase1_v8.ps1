$ErrorActionPreference = "Stop"
$V8 = "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\builds\phase1_stock612_v8"

Write-Host "=== 1. Preparing /tmp/v8 and unmounting vendor_dlkm if mounted ==="
adb shell "umount /vendor_dlkm 2>/dev/null; rm -rf /tmp/v8 && mkdir -p /tmp/v8"
if ($LASTEXITCODE -ne 0) { throw "Failed to prepare /tmp/v8" }

Write-Host "=== 2. Clearing first 4 KB of expdb ==="
adb shell "dd if=/dev/zero of=/dev/block/by-name/expdb bs=4096 count=1 conv=fsync"
if ($LASTEXITCODE -ne 0) { throw "Failed to clear expdb" }

Write-Host "=== 3. Pushing 4 v8 images to /tmp/v8/ ==="
foreach ($f in @("boot_612_v1.img", "vendor_boot_612_v7.img", "dtbo_612_v2.img", "vendor_dlkm_612_v8.img")) {
    Write-Host "  Pushing $f ..."
    adb push "$V8\$f" "/tmp/v8/$f"
    if ($LASTEXITCODE -ne 0) { throw "Failed to push $f" }
}

Write-Host "=== 4. Flashing boot_a, vendor_boot_a, dtbo_a, vendor_dlkm_a ==="
adb shell "dd if=/tmp/v8/boot_612_v1.img of=/dev/block/by-name/boot_a bs=1048576 conv=fsync && dd if=/tmp/v8/vendor_boot_612_v7.img of=/dev/block/by-name/vendor_boot_a bs=1048576 conv=fsync && dd if=/tmp/v8/dtbo_612_v2.img of=/dev/block/by-name/dtbo_a bs=1048576 conv=fsync && blockdev --setrw /dev/block/mapper/vendor_dlkm_a && dd if=/tmp/v8/vendor_dlkm_612_v8.img of=/dev/block/mapper/vendor_dlkm_a bs=1048576 conv=fsync && sync"
if ($LASTEXITCODE -ne 0) { throw "Failed during dd flash!" }

Write-Host "=== 5. Verifying SHA256 of written partitions ==="
adb shell "head -c 67108864 /dev/block/by-name/boot_a | sha256sum; head -c 28983296 /dev/block/by-name/vendor_boot_a | sha256sum; head -c 8388608 /dev/block/by-name/dtbo_a | sha256sum; head -c 26517504 /dev/block/mapper/vendor_dlkm_a | sha256sum; rm -rf /tmp/v8"
if ($LASTEXITCODE -ne 0) { throw "Verification command failed!" }

Write-Host "=== 6. Rebooting to Linux 6.12.38 + XOS 15 ==="
adb reboot
Write-Host "DONE! Rebooting now..."
