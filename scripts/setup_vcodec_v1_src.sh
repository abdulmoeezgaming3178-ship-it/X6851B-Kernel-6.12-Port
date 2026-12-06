#!/bin/bash
set -e

DST=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1
SRC=/root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec

rm -rf "$DST"
mkdir -p "$DST"
cp -a "$SRC/." "$DST/"
# Drop v2/ dir since MT6855 uses v1
rm -rf "$DST/v2"

echo "=== Copied files ==="
find "$DST" -type f | sort

echo ""
echo "=== Inspect v1/mtk_vcodec_enc_pm_plat.c (lines 1-230) ==="
sed -n '1,230p' "$DST/v1/mtk_vcodec_enc_pm_plat.c"
