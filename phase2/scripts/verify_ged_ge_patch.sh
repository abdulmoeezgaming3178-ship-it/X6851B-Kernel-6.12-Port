#!/bin/bash
set -e
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"
echo "=== 1. ged_ge.c source ==="
nl -ba /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/ged/src/ged_ge.c
echo "=== 2. A16 ged_ge_alloc tail (0x27850 - 0x279ac) ==="
llvm-objdump-19 -d --start-address=0x27850 --stop-address=0x279ac "$A16"
echo "=== 3. Check ALL ged_ge_release / ged_ge_free in A16 ==="
llvm-nm-19 "$A16" | grep -i "ge_" || true
