#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"

echo "=== 1. Check A15 mtk_layering_rule_ioctl_compat FULL disassembly (gives EVERY field of A15 drm_mtk_layering_info!) ==="
llvm-objdump-19 -d --disassemble-symbols=mtk_layering_rule_ioctl_compat "$A15"

echo "=== 2. Check sizeof(drm_mtk_layer_config) in A15 vs A16 copy_from_user in layering_rule_start ==="
llvm-objdump-19 -dr --start-address=0xf3d50 --stop-address=0xf4100 "$A15" | grep -E "mul|lsl|mov.*#0x|copy_from_user|__kmalloc|layer_config" | head -n 40
echo "--- A16 ---"
llvm-objdump-19 -dr --start-address=0x14ee80 --stop-address=0x14f350 "$A16" | grep -E "mul|lsl|mov.*#0x|copy_from_user|__kmalloc|layer_config" | head -n 40

echo "=== 3. Check A15 mtk_drm_get_info_ioctl vs A16 ==="
llvm-objdump-19 -d --disassemble-symbols=mtk_drm_get_info_ioctl "$A15" | head -n 45
llvm-objdump-19 -d --disassemble-symbols=mtk_drm_get_info_ioctl "$A16" | head -n 45
