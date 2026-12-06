#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Find X6851B panel driver in A15 & A16 ==="
find "$BASE/stock_a15/unpacked" "$BASE/stock_a16/unpacked" -name '*.ko' | grep -iE 'lcm|panel|amoled|oled|x6851|truly|visionox|tianma|boe|csot|nt3|rm6|icna|hx8|ft8|ili|jd9|vtdr|s6e' | sort

echo "=== 2. Disassemble ccci_md_set_boot_data in A16 ccci_md_all.ko ==="
llvm-objdump-19 -d --disassemble-symbols=ccci_md_set_boot_data "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko" | head -n 140

echo "=== 3. Disassemble get_md_img_type in A16 ccci_util_lib.ko ==="
llvm-objdump-19 -d --disassemble-symbols=get_md_img_type "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | head -n 60

echo "=== 4. Check ccci_mdinit caller of 'Set md boot up data fail' (str @ 0x1f24) ==="
python3 - <<'PY'
import subprocess
out = subprocess.check_output(
    ["llvm-objdump-19", "-d", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/ccci_mdinit"],
    text=True
)
lines = out.splitlines()
# Find adrp/add targeting page 0x1000 + 0xf24
for i, l in enumerate(lines):
    if "#0xf24" in l:
        print(f"--- Hit at line {i} ---")
        for j in range(max(0, i-40), min(len(lines), i+15)):
            print(lines[j])
PY
