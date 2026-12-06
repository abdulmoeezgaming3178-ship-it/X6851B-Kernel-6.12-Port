#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== Compare A15 vs A16 VCP DT nodes ==="
python3 - <<'PY'
import struct, subprocess, tempfile, os, re
base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
for label, p in [
    ("A15", f"{base}/stock_a15/unpacked/vendor_boot/dtb"),
    ("A16", f"{base}/stock_a16/unpacked/vendor_boot/dtb"),
]:
    data = open(p, "rb").read()
    off = data.find(b"\xd0\x0d\xfe\xed")
    sz = struct.unpack_from(">I", data, off+4)[0]
    with tempfile.NamedTemporaryFile(suffix=".dtb", delete=False) as tf:
        tf.write(data[off:off+sz])
        tn = tf.name
    dts = subprocess.check_output(["dtc", "-I", "dtb", "-O", "dts", tn], stderr=subprocess.DEVNULL, text=True)
    os.unlink(tn)
    print(f"=== {label} VCP nodes ===")
    for m in re.finditer(r"(\t\t[^\n]*vcp[^\n]*\{.*?\n\t\t\};)", dts, re.S):
        blk = m.group(1)
        if len(blk) < 4000:
            print(blk)
        else:
            print(blk[:1500], "\n...truncated...")
PY
