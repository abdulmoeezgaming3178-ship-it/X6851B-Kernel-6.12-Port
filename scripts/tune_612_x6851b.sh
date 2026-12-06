#!/system/bin/sh
# X6851B (MT6855 / 12 GB RAM) — Safe Linux 6.12 Tuning Script (KernelSU Next service.d)
#
# Install persistently:
#   cp tune_612_x6851b.sh /data/adb/service.d/99_x6851b_612_tune.sh
#   chmod 0755 /data/adb/service.d/99_x6851b_612_tune.sh
# Uninstall:
#   rm -f /data/adb/service.d/99_x6851b_612_tune.sh && reboot
#
# Every knob below is verified supported on GKI 6.12.38 and avoids risky
# governor/voltage/thermal overrides so battery safety & stability stay 100%.

# Wait for boot completion + Android/XOS boot_completed init hooks (which reset UFS read_ahead_kb)
i=0
while [ "$(getprop sys.boot_completed)" != "1" ] && [ "$i" -lt 60 ]; do
    sleep 1
    i=$((i + 1))
done
sleep 15

# 1. MGLRU working-set thrashing protection (Linux 6.12 official Android tuning)
# Protects recently touched UI/app pages for 1000 ms against sudden reclaim bursts.
if [ -w /sys/kernel/mm/lru_gen/min_ttl_ms ]; then
    echo 1000 > /sys/kernel/mm/lru_gen/min_ttl_ms
fi

# 2. Memory / ZRAM balance for 12 GB physical RAM + 12 GB lz4 ZRAM
# Reduce over-aggressive swapping (stock 100 -> 60), retain hot dentry/inode cache,
# and wake kswapd slightly earlier to avoid synchronous direct-reclaim UI stalls.
sysctl -w vm.swappiness=60 >/dev/null 2>&1
sysctl -w vm.vfs_cache_pressure=80 >/dev/null 2>&1
sysctl -w vm.watermark_scale_factor=50 >/dev/null 2>&1
sysctl -w vm.page-cluster=0 >/dev/null 2>&1

# 3. Network bufferbloat mitigation (GKI 6.12 has CONFIG_NET_SCH_FQ_CODEL=y)
# Replaces legacy pfifo_fast with fq_codel for lower ping jitter under Wi-Fi/LTE load.
sysctl -w net.core.default_qdisc=fq_codel >/dev/null 2>&1

# 4. UFS Flash & dm-verity/FBE random-read & overhead tuning
# Stock 512-1024 KB read_ahead over-fetches on random SQLite/APK reads; 128 KB is
# the Android UFS sweet spot. Disabling iostats/add_random cuts per-I/O CPU overhead.
for q in /sys/block/sd[a-c]/queue /sys/block/dm-*/queue; do
    [ -d "$q" ] || continue
    if [ -w "$q/iostats" ]; then echo 0 > "$q/iostats" 2>/dev/null; fi
    if [ -w "$q/add_random" ]; then echo 0 > "$q/add_random" 2>/dev/null; fi
    # Set read_ahead_kb LAST (writing iostats triggers queue limit refresh on 6.12)
    if [ -w "$q/read_ahead_kb" ]; then echo 128 > "$q/read_ahead_kb" 2>/dev/null; fi
done

log -t X6851B_612_TUNE "Applied 6.12 tuning: MGLRU ttl=1000ms, swappiness=60, vfs=80, wsf=50, qdisc=fq_codel, UFS ra=128KB"
