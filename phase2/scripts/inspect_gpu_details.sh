#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. struct gpufreq_shared_status in 6.12 mtk_gpu_hdrs ==="
grep -rn "struct gpufreq_shared_status" /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/gpufreq/
SHM_H=$(grep -rl "struct gpufreq_shared_status {" /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/mediatek/gpufreq/ | head -n 1)
echo "FILE: $SHM_H"
sed -n '/struct gpufreq_shared_status {/,/^};/p' "$SHM_H"

echo ""
echo "=== 2. Check Moto 5.10 gpufreq_v2.h / gpufreq_v2_default.h (cancunf v1tds35h) ==="
for h in gpufreq_v2.h gpufreq_v2_default.h gpufreq_common.h gpufreq_mt6855.h; do
    URL="https://raw.githubusercontent.com/MotorolaMobilityLLC/kernel-kernel_device_modules-5.10/android-15-release-v1tds35h.83-20-5-5/drivers/gpu/mediatek/gpufreq/v2/include/$h"
    RES=$(curl -sL "$URL")
    if echo "$RES" | grep -q "struct gpufreq_shared_status {"; then
        echo "FOUND A15/5.10 struct gpufreq_shared_status in $URL"
        echo "$RES" | sed -n '/struct gpufreq_shared_status {/,/^};/p'
    fi
done

echo ""
echo "=== 3. m1.15RTM26133109 Makefile (head 120) ==="
head -n 120 /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109/Makefile
