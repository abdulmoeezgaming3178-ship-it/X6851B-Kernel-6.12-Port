#!/bin/bash
V1=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1

echo "=== 1. Check existing phase2 module Makefile pattern ==="
cat /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/drm_a12_compat/Makefile 2>/dev/null || true
ls -la /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/

echo ""
echo "=== 2. Check A16 vdvfs_vqos bandwidth-table parsing ==="
grep -rn -C 15 'bandwidth-table' /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/ | head -n 60

echo ""
echo "=== 3. Check iommu / m4u / smi / dma_contig / aee usage in A15 vcodec ==="
grep -rnE 'iommu|m4u|MTK_M4U|smi_|dma_contig|aee_|mtk_heap|dmabuf_to_secure|is_disable_map_sec|mtk_v4l2_dbg|videobuf2' "$V1" | grep -v 'mtk_v4l2_debug\|mtk_v4l2_err' | head -n 90
