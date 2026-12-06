#!/bin/bash
A15=/root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec
A16=/root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec

echo "=== 1. Check how A16 mtk_vcodec_dec_pm.c & enc_pm.c power on larbs ==="
grep -n -C 5 'larbvdec\|larbvenc' "$A16/mtk_vcodec_dec_pm.c" "$A16/mtk_vcodec_enc_pm.c" | head -n 60

echo ""
echo "=== 2. Check VCP calls in A15 mtk-vcodec ==="
grep -rnE 'vcp_|is_vcp|get_vcp|trigger_vcp|VDEC_MEM_ID|VENC_MEM_ID|VDEC_FEATURE_ID|VENC_FEATURE_ID|VCP_IOMMU' "$A15" | head -n 100

echo ""
echo "=== 3. Check where required MTK headers live in /root/gpu_src/mtk_gpu_hdrs ==="
for h in mtk-interconnect.h slbc_ops.h mtk_heap.h iommu_debug.h iommu_pseudo.h mtk_iommu.h mtk_vcu.h mtk_dma_contig.h aee.h smi_port.h; do
    found=$(find /root/gpu_src/mtk_gpu_hdrs /root/vcodec_src/a15_vcodec -name "$h" 2>/dev/null | head -n 3)
    echo "--- $h ---"
    echo "$found"
done

echo ""
echo "=== 4. Check A15 mtk_vcodec_util.c mtk_vcodec_is_vcp ==="
grep -n -A 35 'mtk_vcodec_is_vcp' "$A15/mtk_vcodec_util.c"
