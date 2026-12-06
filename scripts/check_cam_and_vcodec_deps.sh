#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Check A15 cam_mem_ioctl 0xc0584902 / 0x40044902 / 0x40044903 ==="
llvm-objdump-19 -dr --start-address=0xec4 --stop-address=0xf90 "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko" | head -n 45
echo "--- A15 0x11b8..0x1240 ---"
llvm-objdump-19 -dr --start-address=0x11b8 --stop-address=0x1240 "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko" | head -n 45

echo ""
echo "=== 2. Check A16 mtk-vcodec-dec.ko & enc.ko imports vs stock612 symvers ==="
for m in mtk-vcodec-dec.ko mtk-vcodec-enc.ko; do
    echo "--- $m undefined non-GKI symbols ---"
    llvm-nm-19 -u "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/$m" | awk '{print $2}' | grep -E "mtk_|vcu_|vcp_|slbc|smi|iommu|mmdvfs|cmdq|aee|videogo|interconnect" | head -n 45
done

echo ""
echo "=== 3. Check A15 mtk-vcodec-dec-v1.ko & enc-v1.ko imports ==="
for m in mtk-vcodec-dec-v1.ko mtk-vcodec-enc-v1.ko; do
    echo "--- A15 $m undefined MTK symbols ---"
    llvm-nm-19 -u "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/$m" | awk '{print $2}' | grep -E "mtk_|vcu_|vcp_|slbc|smi|iommu|mmdvfs|cmdq|aee|videogo|interconnect|vcodec" | head -n 45
done
