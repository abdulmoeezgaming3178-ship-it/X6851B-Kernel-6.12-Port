#!/usr/bin/env bash
set -euo pipefail
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A15GF="$BASE/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mtk_gpufreq_wrapper.ko"
A16GF="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk_gpufreq_wrapper.ko"

echo "=== A15 gpufreq_wrapper gpufreq_get_opp_num (full) ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 55 '<gpufreq_get_opp_num>:'
echo "=== A16 gpufreq_wrapper gpufreq_get_opp_num (full) ==="
llvm-objdump-19 -d --reloc "$A16GF" | grep -A 55 '<gpufreq_get_opp_num>:'
echo "=== A15 gpufreq_wrapper_pdrv_probe (used size) ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 70 '<gpufreq_wrapper_pdrv_probe>:' | head -n 75
echo "=== A15 vs A16 gpufreq_wrapper DTB gpueb-support ==="
grep -n -A 10 'gpufreq_wrapper' "$BASE/stock_a15/unpacked/vendor_boot/dtb.dts" 2>/dev/null | head -n 20 || true
