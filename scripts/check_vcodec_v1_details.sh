#!/bin/bash
V1=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1

echo "=== 1. A16 vcp.h lines 75-155 (VCP_IOMMU_DEV & IPI enums) ==="
sed -n '75,155p' /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp/include/vcp.h

echo ""
echo "=== 2. Check VCP_IOMMU / vcp_get_io_device / feature_table usage in V1 ==="
grep -rnE 'VCP_IOMMU|vcp_get_io_device|feature_table|vcp_support|get_vcp_generation|trigger_vcp_halt|vcp_ipidev|VDEC_MEM_ID|VENC_MEM_ID|VDEC_SET_PROP|VENC_SET_PROP|VDEC_VCP_LOG|VENC_VCP_LOG' "$V1"

echo ""
echo "=== 3. Check of_device_id and uniq_dom in dec_drv.c / enc_drv.c ==="
grep -rn -C 12 'of_device_id\|uniq_dom\|mediatek,ipm\|mtk_vcodec_vcp' "$V1/mtk_vcodec_dec_drv.c" "$V1/mtk_vcodec_enc_drv.c"

echo ""
echo "=== 4. Check A16 mtk-vcodec-common.ko exported vcu_func / mtk_vcodec_vcp ==="
grep -E 'mtk_vcodec_vcp|vcu_func|mtk_vcodec_dec|mtk_vcodec_enc' /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612 | awk '{print $2, $3}'

echo ""
echo "=== 5. Check A15 mtk_vcodec_drv.h & vcodec_dvfs.h & mtk_vcu.h vcu_functions struct ==="
grep -rn -A 25 'struct vcu_functions' /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/ "$V1/"
