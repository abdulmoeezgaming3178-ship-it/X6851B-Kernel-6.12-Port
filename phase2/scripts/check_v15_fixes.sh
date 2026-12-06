#!/usr/bin/env bash
set -euo pipefail
echo "=== 1. Check utsname / init_uts_ns in gki612 ==="
grep -n -A 20 "init_uts_ns" /root/gki612/include/linux/utsname.h | head -n 30
grep -n "uts_sem" /root/gki612/include/linux/utsname.h /root/gki612/kernel/utsname.c 2>/dev/null | head -n 20 || true
echo "=== 2. Check VERMAGIC_STRING in kernel/module/main.c ==="
grep -n "vermagic\|utsname" /root/gki612/kernel/module/main.c | head -n 20 || true
echo "=== 3. Check rfkill.ko, cfg80211.ko, wlan_drv_gen4m_6855.ko vermagic & deps ==="
STAGE=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v14/_work/vendor_dlkm_stage/lib/modules
for m in rfkill.ko cfg80211.ko wlan_drv_gen4m_6855.ko wmt_chrdev_wifi.ko; do
  echo "--- $m ---"
  modinfo "$STAGE/$m" | grep -E "filename|vermagic|depends"
done
echo "=== 4. Check rfkill.ko & cfg80211.ko ABI against stock612 symvers ==="
python3 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/scripts/verify_gpufreq_abi.py "$STAGE/rfkill.ko" || true
python3 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/scripts/verify_gpufreq_abi.py "$STAGE/cfg80211.ko" || true
python3 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/scripts/verify_gpufreq_abi.py "$STAGE/wlan_drv_gen4m_6855.ko" || true
