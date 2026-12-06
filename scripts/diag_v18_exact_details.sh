#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. FULL A15 vs A16 mtk-vcu.ko ioctl command comparison ==="
python3 - <<'PY'
import subprocess, re
for ver in ("stock_a15", "stock_a16"):
    ko = f"/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/{ver}/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"
    for fn in ("mtk_vcu_unlocked_ioctl", "mtk_vcu_unlocked_compat_ioctl"):
        out = subprocess.check_output(["llvm-objdump-19", "-d", f"--disassemble-symbols={fn}", ko], text=True)
        lines = out.splitlines()
        cmds = set()
        # Reconstruct mov + movk pairs targeting 0x76xx
        for i, l in enumerate(lines):
            m = re.search(r"mov\s+(w\d+),\s+#0x(76[0-9a-f]{2})", l)
            if m:
                reg, lo = m.group(1), int(m.group(2), 16)
                for j in range(i+1, min(len(lines), i+6)):
                    m2 = re.search(rf"movk\s+{reg},\s+#0x([0-9a-f]+),\s+lsl #16", lines[j])
                    if m2:
                        hi = int(m2.group(1), 16)
                        val = (hi << 16) | lo
                        sz = (val >> 16) & 0x3fff
                        nr = val & 0xff
                        d = (val >> 30) & 3
                        cmds.add((nr, val, d, sz))
                        break
        print(f"--- {ver} {fn} ({len(cmds)} cmds) ---")
        for nr, val, d, sz in sorted(cmds):
            print(f"  nr=0x{nr:02x} cmd=0x{val:08x} dir={d} size={sz} (0x{sz:x})")
PY

echo "=== 2. A16 ccci_util_lib.ko collect_lk_boot_arguments around 0x900..0xa00 ==="
llvm-objdump-19 -dr --disassemble-symbols=collect_lk_boot_arguments \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -A 55 -B 55 '9c0:' | head -n 95

echo "=== 3. A15 ccci_util_lib.ko where md_type_at_lk is written ==="
llvm-objdump-19 -dr "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -B 12 -A 8 'md_type_at_lk\|\.bss+0xc4' | head -n 55

echo "=== 4. A16 tnek_read lines 780..8e0 (what does it copy?) ==="
llvm-objdump-19 -dr --disassemble-symbols=tnek_read \
  "$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/tnek.ko" | tail -n 80
