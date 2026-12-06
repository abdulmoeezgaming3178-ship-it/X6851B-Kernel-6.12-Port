#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. A16 collect_lk_boot_arguments tag string at .rodata.str1.1+0x2924 and A15 md_type_at_lk source ==="
python3 - <<'PY'
import subprocess
ko16 = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
subprocess.run(["llvm-objcopy-19", "--dump-section", ".rodata.str1.1=/tmp/u16.bin", ko16], check=True)
b = open("/tmp/u16.bin", "rb").read()
for off in (0x2924, 0xdf0, 0xb1, 0x124b, 0x2b9d, 0x4b4):
    e = b.find(b"\x00", off)
    print(f"  A16 str 0x{off:x}: {b[off:e].decode('utf-8','replace')!r}")
PY

echo "=== 2. A15 collect_lk_boot_arguments around .bss+0xc4 (md_type_at_lk) ==="
llvm-objdump-19 -dr --disassemble-symbols=collect_lk_boot_arguments \
  "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -B 20 -A 20 '\.bss+0xc4' | head -n 70

echo "=== 3. A15 vs A16 mtk-vcu.ko share_obj field access in VCU_GET_OBJECT (0xc0587609 vs 0xc0487609) & VCU_SET_OBJECT ==="
echo "--- A15 share_obj copy & field reads (0x3870..0x3910) ---"
llvm-objdump-19 -dr --disassemble-symbols=mtk_vcu_unlocked_ioctl \
  "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko" | grep -A 40 '3874:' | head -n 45
echo "--- A16 share_obj copy & field reads (0x2ed0..0x2fa0) ---"
llvm-objdump-19 -dr --disassemble-symbols=mtk_vcu_unlocked_ioctl \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko" | grep -A 50 '2ed4:' | head -n 55

echo "=== 4. A16 elliptic-ultrasound.ko init/probe (why did /dev/elliptic0 get major 488 = fm?) ==="
llvm-nm-19 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko" | grep -iE 'init|probe|chrdev|device_create|major' | head -n 25
strings "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko" | grep -iE 'elliptic|fail|err|alloc|major|unregister' | head -n 25
