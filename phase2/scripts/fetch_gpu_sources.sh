#!/usr/bin/env bash
set -euo pipefail

mkdir -p /root/gpu_src
cd /root/gpu_src

rm -rf m115_rtm m612_ref mtk_gpu_hdrs mtk_gpufreq_a15

echo "=== 1. Sparse-cloning m1.15RTM26133109 (MT6855 1.15@6133110) ==="
git clone --depth=1 --filter=blob:none --no-checkout \
    -b android-15-release-v1tds35h.83-20-5-5 \
    https://github.com/MotorolaMobilityLLC/vendor-mediatek-kernel_modules-gpu.git m115_rtm
cd m115_rtm
git sparse-checkout init --cone
git sparse-checkout set gpu_rgx/m1.15RTM26133109
git checkout
cd /root/gpu_src

echo "=== 2. Sparse-cloning Linux 6.12 GPU refs (m1.15ED6070602 + m25.1RTM6715691) ==="
git clone --depth=1 --filter=blob:none --no-checkout \
    -b android-16-release-w1vo36.88-36-7 \
    https://github.com/MotorolaMobilityLLC/vendor-mediatek-kernel_modules-gpu.git m612_ref
cd m612_ref
git sparse-checkout init --cone
git sparse-checkout set gpu_rgx/m1.15ED6070602 gpu_rgx/m25.1RTM6715691 mt6855
git checkout
cd /root/gpu_src

echo "=== 3. Sparse-cloning Linux 6.12 MTK gpu/mediatek (gpufreq/v2, ged, hal, gpueb) ==="
git clone --depth=1 --filter=blob:none --no-checkout \
    -b android-16-release-w1vo36.88-36-7 \
    https://github.com/MotorolaMobilityLLC/kernel-kernel_device_modules-6.12.git mtk_gpu_hdrs
cd mtk_gpu_hdrs
git sparse-checkout init --cone
git sparse-checkout set drivers/gpu/mediatek drivers/misc/mediatek/include drivers/misc/mediatek/aee
git checkout
cd /root/gpu_src

du -sh /root/gpu_src/*
ls -la /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109
