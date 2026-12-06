#!/usr/bin/env bash
set -euo pipefail
echo "=== 1. vm_mmap_pgoff in gki612/mm/util.c ==="
grep -n -A 45 "^unsigned long vm_mmap_pgoff(" /root/gki612/mm/util.c || true

echo "=== 2. calc_hrt_num second half in v1/mtk_layering_rule_base.c ==="
nl -ba /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/v1/mtk_layering_rule_base.c | sed -n '2600,2720p'

echo "=== 3. Check ALL places in v1/mtk_layering_rule_base.c that write hrt_num ==="
grep -n "hrt_num" /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/v1/mtk_layering_rule_base.c | head -n 60

echo "=== 4. Check A16 mediatek_drm_v1.ko DRM_IOCTL_MTK_LAYERING_RULE_2 or any other ioctl or property ==="
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko
A15=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko
echo "--- A15 vs A16 mtk_layering_rule_ioctl callers / sizes ---"
llvm-nm-19 "$A16" | grep -E "hrt_bound|scenario_decision|fbdc_rule|rollback_to_gpu" | head -n 30
