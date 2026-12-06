#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ged.ko"

echo "=== 1. A16 ged_ge_alloc (0x27784 - 0x279ac) ==="
llvm-objdump-19 -dr --start-address=0x27784 --stop-address=0x279ac "$A16"
echo "=== 2. A16 ged_dispatch around case 100 (0x1278 - 0x1700) ==="
llvm-objdump-19 -dr --start-address=0x1278 --stop-address=0x1700 "$A16"
echo "=== 3. A15 ged_dispatch around case 100 ==="
A15_DISP=$(llvm-nm-19 "$A15" | awk '$3=="ged_dispatch"{print "0x"$1}')
echo "A15 ged_dispatch=$A15_DISP"
python3 -c "s=int('$A15_DISP',16); print(hex(s), hex(s+0x480))"
llvm-objdump-19 -dr --start-address="$A15_DISP" --stop-address=$(python3 -c "print(hex(int('$A15_DISP',16)+0x480))") "$A15" | head -n 120
