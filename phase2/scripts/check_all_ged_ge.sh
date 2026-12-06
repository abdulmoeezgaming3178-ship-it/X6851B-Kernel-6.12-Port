#!/bin/bash
set -e
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"

echo "=== 1. ged_ge.h and ged_ge.c from mtk_gpu_hdrs ==="
grep -rn "GE_ALLOC_STRUCT_NUM" /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/ged/
echo "=== 2. Check A16 ged_dispatch case 100, 101, 102, 105 (search for calls to ged_bridge_ge_*) ==="
llvm-objdump-19 -dr --start-address=0x1278 --stop-address=0x19f0 "$A16" | grep -B 8 -A 4 "ged_bridge_ge_"
echo "=== 3. Disassemble A16 ged_ge_get, ged_ge_set, ged_bridge_ge_get, ged_bridge_ge_set, ged_bridge_ge_info ==="
llvm-objdump-19 -d --start-address=0x279ac --stop-address=0x27f40 "$A16"
