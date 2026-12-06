#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Check ALL ioctl cmds in A15 vs A16 camera_mem.ko ==="
python3 - <<'PY'
import subprocess, re
base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
for label, p in [
    ("A15", f"{base}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko"),
    ("A16", f"{base}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko"),
]:
    out = subprocess.check_output(["llvm-objdump-19", "-d", "--disassemble-symbols=cam_mem_ioctl", p], text=True)
    regs = {}
    cmds = set()
    for ln in out.splitlines():
        m = re.search(r"mov\s+w(\d+),\s+#0x([0-9a-f]+)", ln)
        if m: regs[m.group(1)] = int(m.group(2), 16)
        m2 = re.search(r"movk\s+w(\d+),\s+#0x([0-9a-f]+),\s+lsl #16", ln)
        if m2:
            r = m2.group(1)
            val = (int(m2.group(2), 16) << 16) | regs.get(r, 0)
            regs[r] = val
            if ((val >> 8) & 0xff) == 0x49:
                cmds.add(val)
    print(f"--- {label} camera_mem.ko ---")
    for c in sorted(cmds):
        print(f"  0x{c:08x} (dir={(c>>30)&3} sz=0x{(c>>16)&0x3fff:x} nr=0x{c&0xff:02x})")
PY

echo ""
echo "=== 2. Check A16 cam_mem_ioctl 0x4902 / 0x4903 / 0x4900 copy_to_user ==="
llvm-objdump-19 -dr --start-address=0x9a0 --stop-address=0xb60 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko"

echo ""
echo "=== 3. Check A16 camera_mem.ko symbols (open/ioctl/fops) ==="
llvm-nm-19 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko" | grep -iE "open|ioctl|fops|release"
