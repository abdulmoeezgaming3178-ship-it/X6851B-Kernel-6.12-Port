#!/usr/bin/env bash
set -euo pipefail
A15=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko

echo "=== 1. Check struct drm_mtk_layering_info & drm_mtk_layer_config in A16 headers ==="
grep -rn -A 45 "struct drm_mtk_layering_info {" /root/gpu_src/mtk_gpu_hdrs/ 2>/dev/null | head -n 90 || true
grep -rn -A 35 "struct drm_mtk_layer_config {" /root/gpu_src/mtk_gpu_hdrs/ 2>/dev/null | head -n 70 || true

echo "=== 2. Check A15 dump_disp_info to verify EVERY offset in A15 structs ==="
llvm-objdump-19 -dr --disassemble-symbols=dump_disp_info "$A15"

echo "=== 3. Check A16 dump_disp_info to verify EVERY offset in A16 structs ==="
llvm-objdump-19 -dr --disassemble-symbols=dump_disp_info "$A16" || true

echo "=== 4. Check A16 mtk_drm_get_display_caps_ioctl (0x48) & mtk_drm_get_info_ioctl (0x4a) vs A15 ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_get_display_caps_ioctl "$A15" | head -n 60 || true
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_get_display_caps_ioctl "$A16" | head -n 60 || true
