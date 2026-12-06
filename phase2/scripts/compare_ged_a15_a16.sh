#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"

echo "=== 1. A15 ged_bridge_ge_alloc + ged_ge_alloc ==="
llvm-objdump-19 -d --disassemble-symbols=ged_bridge_ge_alloc,ged_ge_alloc "$A15"
echo "=== 2. A16 ged_bridge_ge_alloc + ged_ge_alloc ==="
llvm-objdump-19 -d --disassemble-symbols=ged_bridge_ge_alloc,ged_ge_alloc "$A16"
echo "=== 3. A15 ged_ioctl ==="
llvm-objdump-19 -d --disassemble-symbols=ged_ioctl "$A15"
echo "=== 4. A16 ged_ioctl ==="
llvm-objdump-19 -d --disassemble-symbols=ged_ioctl "$A16"
