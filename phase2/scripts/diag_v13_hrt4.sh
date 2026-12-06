#!/usr/bin/env bash
set -euo pipefail
A15=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko

echo "=== 1. A15 layering_rule_start 0xf3dc0..0xf4080 ==="
llvm-objdump-19 -dr --start-address=0xf3dc0 --stop-address=0xf4080 "$A15"

echo "=== 2. Check A16 layering_rule_start for ALL negative return values & hrt_num writes ==="
python3 - <<'PY'
import subprocess, re
A16 = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
out = subprocess.check_output(["llvm-objdump-19", "-dr", "--disassemble-symbols=layering_rule_start", A16], text=True)
lines = out.splitlines()
print(f"Total lines in A16 layering_rule_start: {len(lines)}")
for i, l in enumerate(lines):
    if any(k in l for k in ["#0x90]", "#0x94]", "#0x98]", "#0x9c]", "#0xa0]", "#0xa4]", "#0x70]", "#0x80]", "#-0xe", "#-0x16", "#-0xc", "check_disp_info", "set_disp_info", "copy_from_user", "copy_to_user"]):
        print(f"L{i}: {l}")
PY
