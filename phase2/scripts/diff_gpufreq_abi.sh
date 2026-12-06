#!/usr/bin/env bash
set -euo pipefail

mkdir -p /root/gpu_src/a15_gpufreq
BASE_URL="https://raw.githubusercontent.com/MotorolaMobilityLLC/kernel-mtk/android-14-release-u1td34.94-12-7/drivers/gpu/mediatek/gpufreq/v2"
for f in include/gpufreq_v2.h include/gpufreq_ipi.h include/gpufreq_common.h gpufreq_v2.c gpufreq_mt6855.c; do
    mkdir -p "/root/gpu_src/a15_gpufreq/$(dirname "$f")"
    curl -sfL "$BASE_URL/$f" -o "/root/gpu_src/a15_gpufreq/$f"
done

echo "=== A15 struct gpufreq_shared_status ==="
sed -n '/struct gpufreq_shared_status {/,/^};/p' /root/gpu_src/a15_gpufreq/include/gpufreq_v2.h > /tmp/a15_shm.h
sed -n '/struct gpufreq_shared_status {/,/^};/p' /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/gpufreq/v2/include/gpufreq_v2.h > /tmp/a16_shm.h
wc -l /tmp/a15_shm.h /tmp/a16_shm.h
diff -u /tmp/a15_shm.h /tmp/a16_shm.h || true

echo ""
echo "=== DIFF gpufreq_ipi.h (A15 vs A16 6.12) ==="
diff -u /root/gpu_src/a15_gpufreq/include/gpufreq_ipi.h /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/gpufreq/v2/include/gpufreq_ipi.h || true
