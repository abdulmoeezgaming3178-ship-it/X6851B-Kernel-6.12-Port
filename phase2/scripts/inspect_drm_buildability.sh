#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"

echo "=== 1. Check consumers of mediatek_drm_v1.ko in stock A16 modules.dep ==="
grep "mediatek_drm_v1.ko" /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/modules.dep || true
grep "mediatek_drm_v1.ko" /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/modules.dep || true

echo "=== 2. Check mediatek_drm_v1.ko modinfo & Makefile in mtk_gpu_hdrs ==="
modinfo "$A16" | head -n 20
echo "--- Makefile ---"
cat /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/Makefile | head -n 120

echo "=== 3. Check A15 mtk_layering_rule_ioctl_compat vs A16 mtk_layering_rule_ioctl_compat (exact struct field offsets!) ==="
llvm-objdump-19 -d --disassemble-symbols=mtk_layering_rule_ioctl_compat "$A15" | head -n 90
echo "--- A16 compat ---"
llvm-objdump-19 -d --disassemble-symbols=mtk_layering_rule_ioctl_compat "$A16" | head -n 90
