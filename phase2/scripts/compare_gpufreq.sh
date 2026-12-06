#!/usr/bin/env bash
set -euo pipefail
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A15GF="$BASE/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mtk_gpufreq_wrapper.ko"
A16GF="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk_gpufreq_wrapper.ko"
A15GF_PLAT=$(find "$BASE/stock_a15" -name '*gpufreq_mt6855*.ko' 2>/dev/null | head -n 1 || true)
A16GF_PLAT="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk_gpufreq_mt6855.ko"

echo "=== A15 gpufreq_wrapper gpufreq_shared_memory_init & gpufreq_get_opp_num ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 35 '<gpufreq_shared_memory_init>:' || true
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 25 '<gpufreq_get_opp_num>:' || true

echo "=== A16 gpufreq_wrapper gpufreq_shared_memory_init & gpufreq_get_opp_num ==="
llvm-objdump-19 -d --reloc "$A16GF" | grep -A 35 '<gpufreq_shared_memory_init>:' || true
llvm-objdump-19 -d --reloc "$A16GF" | grep -A 25 '<gpufreq_get_opp_num>:' || true

echo "=== A15 vs A16 gpufreq_mt6855: check __gpufreq_get_opp_num_gpu ==="
echo "A15GF_PLAT=$A15GF_PLAT"
if [ -n "$A15GF_PLAT" ]; then
    llvm-objdump-19 -d --reloc "$A15GF_PLAT" | grep -A 25 '<__gpufreq_get_opp_num_gpu>:' || true
    llvm-objdump-19 -d --reloc "$A15GF_PLAT" | grep -A 30 '<__gpufreq_pdrv_probe>:' || true
fi
echo "--- A16 __gpufreq_get_opp_num_gpu ---"
llvm-objdump-19 -d --reloc "$A16GF_PLAT" | grep -A 25 '<__gpufreq_get_opp_num_gpu>:' || true
