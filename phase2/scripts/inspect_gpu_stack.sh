#!/usr/bin/env bash
set -euo pipefail
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Stock A15 pvrsrvkm.ko inspection ==="
A15PVR=$(find "$BASE/stock_a15" "$BASE/backups" -name '*pvr*.ko' 2>/dev/null | head -n 1 || true)
echo "A15PVR=$A15PVR"
if [ -n "$A15PVR" ]; then
    modinfo "$A15PVR" || true
    strings "$A15PVR" | grep -iE '1\.1[0-9]|6133|6070|33\.15|rgx\.fw|bxe|mt6855|PVRVERSION|DDK' | head -n 40
fi

echo ""
echo "=== 2. Stock A16 pvrsrvkm.ko inspection ==="
A16PVR=$(find "$BASE/stock_a16" -name '*pvr*.ko' 2>/dev/null | head -n 1 || true)
echo "A16PVR=$A16PVR"
if [ -n "$A16PVR" ]; then
    modinfo "$A16PVR" || true
    strings "$A16PVR" | grep -iE '25\.1|24\.|1\.1[0-9]|6715|33\.15|rgx\.fw|bxe|mt6855' | head -n 25
fi

echo ""
echo "=== 3. ged_dvfs_init_opp_cost() in Motorola 6.12 ged ==="
curl -sL 'https://raw.githubusercontent.com/MotorolaMobilityLLC/kernel-kernel_device_modules-6.12/android-16-release-w1vo36.88-36-7/drivers/gpu/mediatek/ged/src/ged_dvfs.c' | grep -n -A 45 'ged_dvfs_init_opp_cost(' | head -n 50

echo ""
echo "=== 4. A15 vs A16 mtk_gpufreq_wrapper shared_status size ==="
A15GF=$(find "$BASE/stock_a15" -name '*gpufreq_wrapper*.ko' 2>/dev/null | head -n 1 || true)
A16GF=$(find "$BASE/stock_a16" -name '*gpufreq_wrapper*.ko' 2>/dev/null | head -n 1 || true)
echo "A15GF=$A15GF"
echo "A16GF=$A16GF"
if [ -n "$A15GF" ]; then
    strings "$A15GF" | grep -E 'shared status|gpufreq_wrapper|mt6855' | head -n 10
fi
if [ -n "$A16GF" ]; then
    strings "$A16GF" | grep -E 'shared status|gpufreq_wrapper|mt6855' | head -n 10
fi
