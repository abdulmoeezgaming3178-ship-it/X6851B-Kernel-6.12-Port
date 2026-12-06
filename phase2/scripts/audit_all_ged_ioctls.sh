#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"

echo "=== A15 ged_dispatch calls & size checks ==="
A15_DISP=$(llvm-nm-19 "$A15" | awk '$3=="ged_dispatch"{print "0x"$1}')
llvm-objdump-19 -dr --start-address="$A15_DISP" --stop-address=$(python3 -c "print(hex(int('$A15_DISP',16)+0x900))") "$A15" | grep -B 6 "R_AARCH64_CALL26\s*ged_bridge_" || true

echo "=== A16 ged_dispatch calls & size checks ==="
llvm-objdump-19 -dr --start-address=0x1278 --stop-address=0x1a00 "$A16" | grep -B 6 "R_AARCH64_CALL26\s*ged_bridge_" || true
