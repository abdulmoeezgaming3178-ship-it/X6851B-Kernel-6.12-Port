#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"

RTM="/root/build_pvr_115/pvr"
REF="/root/gpu_src/m612_ref/gpu_rgx/m1.15ED6070602"
REF25="/root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691"

# 1. Fix strlcpy -> strscpy & stdbool.h -> linux/types.h globally in build_pvr_115
grep -rl '\bstrlcpy\b' "$RTM" | xargs -r sed -i 's/\bstrlcpy\b/strscpy/g'
grep -rl '#include <stdbool.h>' "$RTM" | xargs -r sed -i 's|#include <stdbool.h>|#include <linux/types.h>|g'

# 2. Check which env/linux files exist in 6.12 m1.15ED6070602 vs our m1.15RTM26133109
echo "=== Diff sizes of Linux 6.12 env files (RTM vs 6.12 m1.15ED6070602) ==="
for f in \
    services/server/env/linux/env_connection.h \
    services/server/env/linux/osfunc.c \
    services/server/env/linux/pmr_os.c \
    services/server/env/linux/physmem_dmabuf.c \
    services/server/env/linux/physmem_osmem_linux.c \
    services/server/env/linux/pvr_procfs.c \
    services/server/env/linux/pvr_debug.c \
    services/server/env/linux/pvr_drm.c \
    services/server/env/linux/pvr_platform_drv.c \
    services/server/env/linux/pvr_sync_file.c \
    services/server/env/linux/pvr_sw_fence.c \
    services/server/env/linux/pvr_fence.c \
    services/server/env/linux/pvr_ion_stats.c \
    services/server/env/linux/rogue_trace_events.h \
    services/server/env/linux/pvr_fence_trace.h \
    services/system/volcanic/rgx_mtk/ion_support.c; do
    if [ -f "$REF/$f" ]; then
        dl=$(diff -u "$RTM/$f" "$REF/$f" | wc -l || true)
        echo "  $f : diff=$dl lines"
    else
        echo "  $f : NOT IN REF (checking rogue path)"
        alt="${f/volcanic/rogue}"
        if [ -f "$REF/$alt" ]; then
            dl=$(diff -u "$RTM/$f" "$REF/$alt" | wc -l || true)
            echo "    -> $alt : diff=$dl lines"
        fi
    fi
done

# 3. Re-run pass 3 to get the clean list of ALL remaining errors without strlcpy noise
make -C /root/gki612 M="$RTM" ARCH=arm64 LLVM=1 LLVM_IAS=1 -k -j"$(nproc)" modules > /root/pvr_pass3.log 2>&1 || true
echo "=== PASS 3 ERROR SUMMARY ==="
grep "error:" /root/pvr_pass3.log | sed 's/:[0-9]*:[0-9]*:.*//' | sort | uniq -c | sort -nr
echo "=== PASS 3 ALL UNIQUE ERRORS (first 80) ==="
grep "error:" /root/pvr_pass3.log | sort -u | head -n 80
