#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A15_VDEC="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec-v1.ko"
A16_VDEC="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec.ko"
A15_VENC="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc-v1.ko"
A16_VENC="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc.ko"

echo "=== 1. Check vdec@16000000 & venc@17000000 tail (vcp vs vcu properties!) ==="
python3 - <<'PY'
import struct, subprocess, tempfile, os, re
base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
for label, p in [
    ("A15_DTB", f"{base}/stock_a15/unpacked/vendor_boot/dtb"),
    ("A16_DTB", f"{base}/stock_a16/unpacked/vendor_boot/dtb"),
    ("A15_DTBO", f"{base}/stock_a15/dtbo.img"),
    ("A16_DTBO", f"{base}/stock_a16/dtbo.img"),
]:
    data = open(p, "rb").read()
    off = data.find(b"\xd0\x0d\xfe\xed")
    if off < 0: continue
    sz = struct.unpack_from(">I", data, off+4)[0]
    with tempfile.NamedTemporaryFile(suffix=".dtb", delete=False) as tf:
        tf.write(data[off:off+sz])
        tn = tf.name
    dts = subprocess.check_output(["dtc", "-I", "dtb", "-O", "dts", tn], stderr=subprocess.DEVNULL, text=True)
    os.unlink(tn)
    print(f"--- {label} ---")
    for ln in dts.splitlines():
        if any(k in ln.lower() for k in ["vcp-support", "vcp_support", "vcu-off", "vcu_off", "mediatek,vcu", "mediatek,vcp", "dec_is_support", "enc_is_support", "vcp-enable", "vcp_enable", "use-vcp"]):
            print(" ", ln.strip())
PY

echo ""
echo "=== 2. Check A15 vs A16 mtk-vcodec-dec vdec_vcp_ipi_send & vdec_vcp_init ==="
echo "--- A15 vdec_vcp_init / vdec_vcp_ipi_send ---"
llvm-objdump-19 -dr --disassemble-symbols=vdec_vcp_init "$A15_VDEC" | grep -E "mov\s+w|str|0xa10|bl\s|mtk_ipi_send|vdec_vcp" | head -n 50 || true
echo "--- A16 vdec_vcp_init ---"
llvm-objdump-19 -dr --disassemble-symbols=vdec_vcp_init "$A16_VDEC" | grep -E "mov\s+w|str|0xa10|bl\s|mtk_ipi_send|vdec_vcp" | head -n 50 || true

echo ""
echo "=== 3. Check A15 vs A16 vdec_vcp_ipi_send (IPI ID & len!) ==="
echo "--- A15 mtk_ipi_send callers in vdec & venc ---"
llvm-objdump-19 -dr "$A15_VDEC" | grep -B 10 "R_AARCH64_CALL26.*mtk_ipi_send" | head -n 45 || true
llvm-objdump-19 -dr "$A15_VENC" | grep -B 10 "R_AARCH64_CALL26.*mtk_ipi_send" | head -n 45 || true
echo "--- A16 mtk_ipi_send callers in vdec & venc ---"
llvm-objdump-19 -dr "$A16_VDEC" | grep -B 10 "R_AARCH64_CALL26.*mtk_ipi_send" | head -n 45 || true
llvm-objdump-19 -dr "$A16_VENC" | grep -B 10 "R_AARCH64_CALL26.*mtk_ipi_send" | head -n 45 || true
