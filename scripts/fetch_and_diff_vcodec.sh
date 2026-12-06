#!/bin/bash
set -euo pipefail
mkdir -p /root/vcodec_src
cd /root/vcodec_src

if [ ! -d a15_vcodec/.git ]; then
    git clone --depth=1 --filter=blob:none --no-checkout \
        -b android-14-release-u1td34.94-12-7 \
        https://github.com/MotorolaMobilityLLC/kernel-mtk.git a15_vcodec
    cd a15_vcodec
    git sparse-checkout init --cone
    git sparse-checkout set drivers/media/platform/mtk-vcodec drivers/media/platform/mtk-vcu
    git checkout
    cd /root/vcodec_src
fi

cd /root/gpu_src/mtk_gpu_hdrs
git sparse-checkout add drivers/media/platform/mtk-vcodec drivers/media/platform/mtk-vcu drivers/misc/mediatek/vcp

echo "=== Line counts & diff stats: A15 vs A16 mtk-vcodec ==="
diff -rq /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec || true
echo ""
echo "=== Diff vdec_ipi_msg.h ==="
diff -u /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/vdec_ipi_msg.h /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/vdec_ipi_msg.h | head -n 120 || true
echo ""
echo "=== Diff venc_ipi_msg.h ==="
diff -u /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/venc_ipi_msg.h /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/venc_ipi_msg.h | head -n 120 || true
