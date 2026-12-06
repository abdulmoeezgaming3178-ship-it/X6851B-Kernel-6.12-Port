#!/bin/bash
set -e
echo "=== 1. Check ged_ge / BridgeID 100 in stock A15 vs stock A16 ged.ko ==="
A15_GED="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/vendor_dlkm/lib/modules/ged.ko"
A16_GED="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/vendor_dlkm/lib/modules/ged.ko"
echo "--- A15 ged.ko GE symbols ---"
llvm-nm-19 "$A15_GED" | grep -iE "ged_ge|bridge_ge|ged_ioctl|ged_dispatch" || true
echo "--- A16 ged.ko GE symbols ---"
llvm-nm-19 "$A16_GED" | grep -iE "ged_ge|bridge_ge|ged_ioctl|ged_dispatch" || true
echo "=== 2. Check GED source in /root/gpu_src (or rama / MTK headers) ==="
find /root -iname "*ged*ge*" -o -iname "ged_bridge.c" -o -iname "ged_ioctl*" 2>/dev/null | head -n 30
echo "=== 3. Check ALL lines from pid 852 (allocator@4.0) in v11 logcat ==="
python3 - << 'EOF'
with open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/logs/run_20261205_2207_v11_612_BOOT/logcat_all.txt', 'r', encoding='utf-16', errors='replace') as f:
    cnt = 0
    for l in f:
        if '  852 ' in l:
            print(l, end='')
            cnt += 1
            if cnt >= 50: break
EOF
