#!/bin/bash
set -e
echo "=== 1. gki612/drivers/gpu/drm/drm_ioctl.c lines 790-895 ==="
nl -ba /root/gki612/drivers/gpu/drm/drm_ioctl.c | sed -n '790,895p'
echo "=== 2. mtk_layering_rule_base.c layering_rule_start lines 5005-5160 ==="
nl -ba /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/mtk_layering_rule_base.c | sed -n '5005,5160p'
echo "=== 3. Check A16 layering_rule_start lines 0x14ed90-0x14f000 ==="
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
llvm-objdump-19 -dr --start-address=0x14ed90 --stop-address=0x14efe8 "$A16"
