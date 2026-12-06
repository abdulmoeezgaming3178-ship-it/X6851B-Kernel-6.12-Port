#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Strings in A15 vs A16 ccci_util_lib.ko for atag/chosen/mdinfo/rat ==="
echo "--- A15 ccci_util_lib.ko ---"
strings "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -iE 'atag|chosen|mdinfo|md_info|md_type|rat|hdr|ver|tag_inf|boot_data|lk_load' | head -n 50
echo "--- A16 ccci_util_lib.ko ---"
strings "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -iE 'atag|chosen|mdinfo|md_info|md_type|rat|hdr|ver|tag_inf|boot_data|lk_load' | head -n 50

echo "=== 2. Check strings in ccci_md_set_boot_data (.rodata.str1.1 offsets) ==="
python3 - <<'PY'
import subprocess
ko = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
# Extract .rodata.str1.1 section raw bytes
subprocess.run(["llvm-objcopy-19", "--dump-section", ".rodata.str1.1=/tmp/ccci_str.bin", ko], check=True)
b = open("/tmp/ccci_str.bin", "rb").read()
for off in [0x11ec9, 0x169cc, 0xe996, 0x15f41, 0x735e, 0x18e53, 0x1145c, 0xf8f6, 0x12c93, 0xa7b7, 0x5a84, 0x175ee]:
    end = b.find(b"\x00", off)
    print(f"  0x{off:x}: {b[off:end].decode('utf-8', 'replace')!r}")
PY

echo "=== 3. Check A15 vs A16 ccci_md_set_boot_data symbols & check_rat_at_md_img ==="
llvm-objdump-19 -dr --disassemble-symbols=check_rat_at_md_img \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | head -n 60
llvm-objdump-19 -dr --disassemble-symbols=set_soc_md_rt_rat_by_idx \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | head -n 60
