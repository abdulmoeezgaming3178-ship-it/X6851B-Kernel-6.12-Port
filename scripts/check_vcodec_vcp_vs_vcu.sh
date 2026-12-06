#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. A15 vs A16 vcodec/vcp/vcu modules ==="
echo "--- A15 ---"
find "$BASE/stock_a15/unpacked" -name "*.ko" | grep -iE "vcodec|vdec|venc|vcu|vcp|videogo" | sort
echo "--- A16 ---"
find "$BASE/stock_a16/unpacked" -name "*.ko" | grep -iE "vcodec|vdec|venc|vcu|vcp|videogo" | sort

echo ""
echo "=== 2. Compare A15 vs A16 vcodec DT nodes ==="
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
    print(f"=== {label} vcodec / vdec / venc / vcu DT nodes ===")
    for m in re.finditer(r"(\t\t[^\n]*(?:vcodec|vdec|venc|vcu)[^\n]*\{.*?\n\t\t\};)", dts, re.S):
        blk = m.group(1)
        if "compatible" in blk:
            print(blk[:1200])
            if len(blk) > 1200: print("  ...truncated...")
PY

echo ""
echo "=== 3. Check A15 vs A16 vdec_vcp_ipi_send & vdec_ipi_msg struct size ==="
A15_VDEC=$(find "$BASE/stock_a15/unpacked" -name "*vcodec*dec*.ko" | head -n 1)
A16_VDEC=$(find "$BASE/stock_a16/unpacked" -name "*vcodec*dec*.ko" | head -n 1)
echo "A15_VDEC=$A15_VDEC"
echo "A16_VDEC=$A16_VDEC"
if [ -n "$A15_VDEC" ]; then
    echo "--- A15 vdec_vcp_ipi_send / ipi_send ---"
    llvm-nm-19 "$A15_VDEC" | grep -iE "ipi_send|vcp_dec|vcu_dec|vdec_if_get_param|vdec_vcp" | head -n 30
fi
if [ -n "$A16_VDEC" ]; then
    echo "--- A16 vdec_vcp_ipi_send / ipi_send ---"
    llvm-nm-19 "$A16_VDEC" | grep -iE "ipi_send|vcp_dec|vcu_dec|vdec_if_get_param|vdec_vcp" | head -n 30
fi
