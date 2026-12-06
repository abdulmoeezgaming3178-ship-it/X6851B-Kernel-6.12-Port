#!/bin/bash
V1=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1

echo "=== 1. mtk_vcodec_util.c top 90 lines ==="
sed -n '1,90p' "$V1/mtk_vcodec_util.c"

echo ""
echo "=== 2. mtk_vcodec_dec_pm.c larb init (lines 80-185) ==="
sed -n '80,185p' "$V1/mtk_vcodec_dec_pm.c"

echo ""
echo "=== 3. mtk_vcodec_enc_pm.c larb init (lines 60-130) ==="
sed -n '60,130p' "$V1/mtk_vcodec_enc_pm.c"

echo ""
echo "=== 4. v1/mtk_vcodec_dec_pm_plat.c regulator & bw (lines 280-360) ==="
sed -n '280,360p' "$V1/v1/mtk_vcodec_dec_pm_plat.c"

echo ""
echo "=== 5. v1/mtk_vcodec_enc_pm_plat.c regulator & bw (lines 225-320) ==="
sed -n '225,320p' "$V1/v1/mtk_vcodec_enc_pm_plat.c"
