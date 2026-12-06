#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
DRM="/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2"

echo "=== 1. Check A15 layering_rule_start first 100 instructions (struct drm_mtk_layering_info & layer_config offsets!) ==="
llvm-objdump-19 -d --start-address=0xf3b5c --stop-address=0xf3cf0 "$A15"

echo "=== 2. Check A16 layering_rule_start first 80 instructions ==="
llvm-objdump-19 -d --start-address=0x14ed90 --stop-address=0x14eec0 "$A16"

echo "=== 3. Check mtk_layering_rule_base.c in mtk_gpu_hdrs ==="
grep -rn -C 10 "mtk_layering_rule_ioctl\|LYE_CRTC\|SKIP_CONFIG\|PLANE_ALPHA\|ALPHA_CON" "$DRM" | head -n 80
