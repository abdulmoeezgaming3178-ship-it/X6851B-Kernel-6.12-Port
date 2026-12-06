#!/bin/bash
set -e
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"

echo "=== 1. Check A16 layering_rule_start _copy_layer_info_from_disp (0x14f180 - 0x14f400) ==="
llvm-objdump-19 -dr --start-address=0x14f180 --stop-address=0x14f380 "$A16"

echo "=== 2. Check vm_mmap / mmap / drm_ / crtc / plane exports in Module.symvers.stock612 ==="
grep -E "\t(vm_mmap|vm_munmap|do_mmap|drm_property_create|drm_object_attach_property|drm_mode_object|drm_atomic_|drm_plane_|drm_crtc_)" /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612 | head -n 60

echo "=== 3. Check if vendor_a or super image exists in workspace ==="
find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port -maxdepth 4 -iname "*vendor*.img" -o -iname "super.img" 2>/dev/null
