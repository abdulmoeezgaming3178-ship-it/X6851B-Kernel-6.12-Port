#!/bin/bash

echo "=== 1. Check ARM64 kprobe pre_handler return 1 behavior in /root/gki612 ==="
grep -n -C 15 'pre_handler' /root/gki612/arch/arm64/kernel/probes/kprobes.c | head -n 55

echo ""
echo "=== 2. Check vendor_dlkm v17 modules.load order for our target modules ==="
LOAD=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/vendor_dlkm_stage/lib/modules/modules.load
grep -nE 'mediatek_drm|drm_a12_compat|mtk-vcu|mtk-vcodec|ccci_util|tnek|sensorhub|hf_manager|camera_mem|elliptic|mt6855-afe|fmradio' "$LOAD"

echo ""
echo "=== 3. Check elliptic-ultrasound.ko modinfo name & init_module call to elliptic_driver_cleanup ==="
ELL=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko
modinfo "$ELL" | grep -E 'name|filename|depends'
echo "--- Check init_module calls to elliptic_driver_cleanup ---"
llvm-objdump -dr --disassemble-symbols=init_module "$ELL" | grep -B 6 -A 4 'elliptic_driver_cleanup'
