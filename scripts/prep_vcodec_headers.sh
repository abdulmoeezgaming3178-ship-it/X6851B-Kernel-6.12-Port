#!/bin/bash
set -e

echo "=== 1. Sparse-checkout needed MTK headers in /root/gpu_src/mtk_gpu_hdrs ==="
cd /root/gpu_src/mtk_gpu_hdrs
git sparse-checkout add \
  drivers/misc/mediatek/slbc \
  drivers/misc/mediatek/mtk-interconnect \
  drivers/misc/mediatek/iommu \
  drivers/dma-buf/heaps \
  drivers/media/platform/mtk-videobuf \
  drivers/misc/mediatek/smi \
  drivers/memory/mediatek \
  include/soc/mediatek \
  include/linux/soc/mediatek \
  include/dt-bindings/memory \
  2>&1 | tail -n 20 || true

echo "=== 2. Verify headers found ==="
for h in mtk-interconnect.h slbc_ops.h mtk_heap.h iommu_debug.h mtk_iommu.h mtk_vcu.h vcp.h vcp_status.h mtk-smi-dbg.h; do
    f=$(find /root/gpu_src/mtk_gpu_hdrs -name "$h" 2>/dev/null | head -n 2)
    echo "$h -> $f"
done

echo ""
echo "=== 3. Inspect A15 v1/mtk_vcodec_dec_pm_plat.c & enc_pm_plat.c DT table parsing ==="
sed -n '1,230p' /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/v1/mtk_vcodec_dec_pm_plat.c
