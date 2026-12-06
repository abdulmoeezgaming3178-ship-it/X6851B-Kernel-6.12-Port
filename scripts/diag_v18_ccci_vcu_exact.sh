#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. A16 collect_lk_boot_arguments 0x890..0x9d0 ==="
llvm-objdump-19 -dr --disassemble-symbols=collect_lk_boot_arguments \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -A 50 -B 35 '92c:' | head -n 75

echo "=== 2. A15 ccci_util_lib.ko collect_lk_boot_arguments / md_type_at_lk write ==="
llvm-nm-19 "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -iE 'collect_lk|boot_arg|lk_info|md_info|md_type' | head -n 20
llvm-objdump-19 -dr --disassemble-symbols=collect_lk_boot_arguments \
  "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" 2>/dev/null | grep -B 20 -A 25 '\.bss+0xc4' | head -n 65 || true

echo "=== 3. A15 vs A16 mtk-vcu.ko share_obj layout in VCU_SET_OBJECT / VCU_GET_OBJECT / VCU_GET_LOG_OBJECT ==="
echo "--- A15 mtk_vcu_unlocked_ioctl around 0x3290 (0x40587600) ---"
llvm-objdump-19 -dr --disassemble-symbols=mtk_vcu_unlocked_ioctl \
  "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko" | grep -A 35 '3290:' | head -n 40
echo "--- A16 mtk_vcu_unlocked_ioctl around 0x2e48 (0x40487600) ---"
llvm-objdump-19 -dr --disassemble-symbols=mtk_vcu_unlocked_ioctl \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko" | grep -A 35 '2e48:' | head -n 40

echo "=== 4. Check A16 ccci_util_lib.ko strings for tag names in collect_lk_boot_arguments ==="
python3 - <<'PY'
import subprocess
ko = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
subprocess.run(["llvm-objcopy-19", "--dump-section", ".rodata.str1.1=/tmp/ccci_u_str.bin", ko], check=True)
b = open("/tmp/ccci_u_str.bin", "rb").read()
for s in b.split(b"\x00"):
    t = s.decode("ascii", "ignore")
    if any(k in t for k in ("md1_info", "md_type", "md1_", "hdr_", "boot_arg", "lk_load", "MTK_MD_CAP", "postfix")):
        print(" ", repr(t))
PY
