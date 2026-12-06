#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

python3 - <<'PY'
import subprocess, re, struct, tempfile, os

base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
for label, p in [
    ("A15", f"{base}/stock_a15/unpacked/vendor_boot/dtb"),
    ("A16", f"{base}/stock_a16/unpacked/vendor_boot/dtb"),
]:
    data = open(p, "rb").read()
    # Find first FDT magic 0xd00dfeed
    off = data.find(b"\xd0\x0d\xfe\xed")
    sz = struct.unpack_from(">I", data, off + 4)[0]
    with tempfile.NamedTemporaryFile(suffix=".dtb", delete=False) as tf:
        tf.write(data[off:off+sz])
        tname = tf.name
    dts = subprocess.check_output(["dtc", "-I", "dtb", "-O", "dts", tname], stderr=subprocess.DEVNULL, text=True)
    os.unlink(tname)
    m = re.search(r"scp@1c700000\s*\{.*?\n\t\t\};", dts, re.S)
    print(f"=== {label} scp@1c700000 (dtb size={sz}) ===")
    if not m:
        print("NOT FOUND")
        continue
    blk = m.group(0)
    for prop in ["recv-table", "send-table", "mbox-count"]:
        pm = re.search(rf"{prop}\s*=\s*<([^>]+)>;", blk)
        if pm:
            vals = [int(x, 0) for x in pm.group(1).split()]
            print(f"  {prop} ({len(vals)} u32s):")
            for i in range(0, len(vals), 4):
                row = vals[i:i+4]
                print("   ", " ".join(f"{v:3d}(0x{v:02x})" for v in row))
PY

echo ""
echo "=== A16 ccci_fsm_scp fsm_scp_init0 ==="
llvm-objdump-19 -dr --disassemble-symbols=fsm_scp_init0 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_fsm_scp.ko" | head -n 90
