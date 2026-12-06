#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Check exports of A16 mtk-vcodec-dec.ko & mtk-vcodec-enc.ko ==="
for m in mtk-vcodec-dec.ko mtk-vcodec-enc.ko; do
    echo "--- $m exports ---"
    llvm-nm-19 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/$m" | grep "__ksymtab_" || echo "(none)"
done

echo ""
echo "=== 2. Check A15 mtk-vcodec Makefile (exact files in mtk-vcodec-dec-v1 & enc-v1) ==="
cat /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/Makefile

echo ""
echo "=== 3. Check A16 mtk-vcodec BUILD.bazel ==="
cat /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/BUILD.bazel | head -n 90

echo ""
echo "=== 4. Check who uses SCP IPI 29 (0x1d) and why vow_ipi_send fails ==="
for m in mtk-vow.ko mtk-scp-vow.ko sensorhub.ko; do
    p="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/$m"
    if [ -f "$p" ]; then
        echo "--- A16 $m ---"
        llvm-objdump-19 -dr "$p" | grep -B 6 "mtk_ipi_send\|mtk_ipi_register" | grep -E "mov\s+w1,|mtk_ipi_" | head -n 20 || true
    fi
    p15="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/$m"
    if [ -f "$p15" ]; then
        echo "--- A15 $m ---"
        llvm-objdump-19 -dr "$p15" | grep -B 6 "mtk_ipi_send\|mtk_ipi_register" | grep -E "mov\s+w1,|mtk_ipi_" | head -n 20 || true
    fi
done
