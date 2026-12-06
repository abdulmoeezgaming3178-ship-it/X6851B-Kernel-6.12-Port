#!/bin/bash
set -e
echo "=== 1. Disassemble 0xa0970 in libsrv_um.so ==="
llvm-objdump-19 -d --start-address=0xa0970 --stop-address=0xa0b00 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so
echo "=== 2. Check ALL diffs in /root/build_pvr_115/pvr vs m1.15RTM26133109 ==="
diff -rq /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109 /root/build_pvr_115/pvr | grep -v "\.o$\|\.ko$\|\.cmd$\|\.mod\|\.d$\|Module\|modules\|Only in /root/build" || true
echo "=== 3. Check ALL KERNEL_VERSION(6, ...) in m25.1RTM6715691 ==="
grep -rn "KERNEL_VERSION(6," /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/ | head -n 60
