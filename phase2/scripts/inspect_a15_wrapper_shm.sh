#!/usr/bin/env bash
set -euo pipefail
A15GF="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mtk_gpufreq_wrapper.ko"
echo "=== A15 gpufreq_wrapper_pdrv_probe 3fc0..4050 (SHM init) ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 80 '3fb8:' | head -n 80
echo "=== A15 gpufreq_get_working_table ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 50 '<gpufreq_get_working_table>:'
echo "=== A15 gpufreq_ipi_to_gpueb 0..45 ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 45 '<gpufreq_ipi_to_gpueb>:'
