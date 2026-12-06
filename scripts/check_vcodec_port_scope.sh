#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Check line counts of A15 mtk-vcodec v1 source files ==="
wc -l /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/*.c \
      /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/vdec/*.c \
      /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/venc/*.c \
      /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/v1/*.c

echo ""
echo "=== 2. Check diff size of vdec_vcp_if.c & venc_vcp_if.c (A15 vs A16) ==="
diff -u /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/vdec/vdec_vcp_if.c /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/vdec/vdec_vcp_if.c | wc -l || true
diff -u /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/venc/venc_vcp_if.c /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/venc/venc_vcp_if.c | wc -l || true
diff -u /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/mtk_vcodec_dec.c /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/mtk_vcodec_dec.c | wc -l || true

echo ""
echo "=== 3. Check ALL callers of mtk-vcodec-common.ko in stock_a16 ==="
for m in mtk-vcu.ko videogo.ko mtk-vcodec-sys-api.ko; do
    p="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/$m"
    if [ -f "$p" ]; then
        echo "--- $m imports from vcodec ---"
        llvm-nm-19 -u "$p" | grep -iE "vcodec|vcu|vdec|venc|v4l" || true
    fi
done

echo ""
echo "=== 4. Check A15 vs A16 mtk-vow.ko & scp IPI 29 (0x1d) ==="
llvm-objdump-19 -dr "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/scp.ko" | grep -B 4 "mtk_ipi_send" | head -n 30 || true
echo "--- Check which A16 module sends SCP IPI 29 (0x1d) ---"
for ko in "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/"*.ko; do
    if llvm-nm-19 -u "$ko" 2>/dev/null | grep -q "scp_ipidev"; then
        echo "uses scp_ipidev: $(basename "$ko")"
    fi
done
