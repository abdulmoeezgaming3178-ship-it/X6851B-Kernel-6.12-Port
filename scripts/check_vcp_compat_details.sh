#!/bin/bash
V1=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1
echo "=== feature_table / VCP_IOMMU / vcp_support / trigger_vcp / get_vcp_gen / vcp_ipidev ==="
grep -rnE 'feature_table|VCP_IOMMU|vcp_support|trigger_vcp|get_vcp_gen|vcp_ipidev' "$V1"
echo ""
echo "=== A16 vcp_feature_define.h ==="
cat /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp/rv/vcp_feature_define.h
echo ""
echo "=== Check A16 vcp_status.h vs vdec_vcp_if.c ==="
grep -n 'vcp_cmd_ex\|vcp_get_ipidev\|vcp_register_feature_ex\|feature_table' /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/vdec/vdec_vcp_if.c | head -n 30
