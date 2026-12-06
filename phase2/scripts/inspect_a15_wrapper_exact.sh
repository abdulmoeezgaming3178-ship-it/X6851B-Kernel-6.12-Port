#!/usr/bin/env bash
set -euo pipefail
A15GF="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mtk_gpufreq_wrapper.ko"
echo "=== X6851B A15 mtk_gpufreq_wrapper.ko symbols ==="
llvm-nm-19 "$A15GF" | grep -E 'gpufreq_shared|ipi|working_table|gpufreq_commit|power_control|opp_num'
echo "=== Disasm gpufreq_wrapper_pdrv_probe (lines 75..180) ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 160 '<gpufreq_wrapper_pdrv_probe>:' | tail -n 95
echo "=== Disasm gpufreq_ipi_to_gpueb ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 60 '<gpufreq_ipi_to_gpueb>:' || true
echo "=== Disasm gpufreq_commit ==="
llvm-objdump-19 -d --reloc "$A15GF" | grep -A 60 '<gpufreq_commit>:' || true
echo "=== Strings in A15 mtk_gpufreq_wrapper.ko (CMD_*) ==="
strings "$A15GF" | grep -E '^CMD_|MEM_ID|IPI_ID|shared status|gpufreq_ipi' | head -n 40
