#!/bin/bash
set -e
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"

echo "=== 1. A16 ged_dispatch prologue & case 100-107 (0x1278 - 0x13c0) ==="
llvm-objdump-19 -d --start-address=0x1278 --stop-address=0x13c0 "$A16"
echo "=== 2. A16 ged_ge_init .. ged_bridge_ge_info (0x276c0 - 0x27f40) ==="
llvm-objdump-19 -d --start-address=0x276c0 --stop-address=0x27f40 "$A16"
echo "=== 3. Check ged_ge.h / ged_bridge.h in /root/gpu_src/mtk_gpu_hdrs for GE_ALLOC_STRUCT_NUM ==="
grep -rn -C 8 "GE_ALLOC_STRUCT_NUM\|GED_BRIDGE_COMMAND_GE_" /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/ged/
