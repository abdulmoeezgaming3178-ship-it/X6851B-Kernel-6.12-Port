#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"

cd /root/gpu_src/mtk_gpu_hdrs
git sparse-checkout add include drivers/misc/mediatek/pbm drivers/soc/mediatek/devapc drivers/clk/mediatek
echo "=== Updated mtk_gpu_hdrs ==="

# 1. Test baseline 6.12 mtk_gpufreq_wrapper.ko
bash /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/scripts/test_build_gpufreq_wrapper.sh

# 2. Fix stdarg.h -> linux/stdarg.h & silence -Wdeclaration-after-statement in PowerVR 1.15 and re-run pass 2
cd /root/build_pvr_115/pvr
sed -i 's/-Wdeclaration-after-statement/-Wno-declaration-after-statement/g' Makefile
grep -rl '#include <stdarg.h>' . | xargs -r sed -i 's|#include <stdarg.h>|#include <linux/stdarg.h>|g'

make -C /root/gki612 M=/root/build_pvr_115/pvr ARCH=arm64 LLVM=1 LLVM_IAS=1 -k -j"$(nproc)" modules > /tmp/pvr_build_pass2.log 2>&1 || true
echo "=== PVR 1.15 PASS 2 ERROR COUNT BY FILE ==="
grep "error:" /tmp/pvr_build_pass2.log | sed 's/:[0-9]*:[0-9]*:.*//' | sort | uniq -c | sort -nr | head -n 30
echo "=== PVR 1.15 PASS 2 FIRST 50 UNIQUE ERRORS ==="
grep "error:" /tmp/pvr_build_pass2.log | sort -u | head -n 50
