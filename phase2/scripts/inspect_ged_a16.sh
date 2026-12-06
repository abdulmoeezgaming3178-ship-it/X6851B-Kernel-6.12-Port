#!/bin/bash
set -e
echo "=== 1. ged_bridge_id.h around 100 ==="
nl -ba /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/ged/include/ged_bridge_id.h | head -n 120
echo "=== 2. Check A16 ged.ko symbols (ged_ge / ged_bridge / ged_dispatch / ged_ioctl) ==="
A16_GED="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v11/_work/vendor_dlkm_stage/lib/modules/ged.ko"
llvm-nm-19 "$A16_GED" | grep -iE "ged_ge|bridge_ge|ged_dispatch|ged_ioctl|ged_ge_alloc" || true
echo "=== 3. Disassemble ged_dispatch in A16 ged.ko ==="
llvm-objdump-19 -d --disassemble=ged_dispatch "$A16_GED" | head -n 120
