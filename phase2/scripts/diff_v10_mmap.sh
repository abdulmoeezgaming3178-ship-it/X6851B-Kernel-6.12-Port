#!/bin/bash
set -e
echo "=== 1. Disassemble 0xa75c0 in libsrv_um.so (who calls mmap) ==="
llvm-objdump-19 -d --start-address=0xa75c0 --stop-address=0xa7760 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so
echo "=== 2. m25.1RTM6715691 PVRSRV_MMap ==="
grep -rn -A 75 "PVRSRV_MMap(" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/pvr_bridge_k.c
echo "=== 3. Check ALL diffs in services/server/env/linux/pmr_os.c between our v10 and m115 original ==="
diff -u /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109/services/server/env/linux/pmr_os.c /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c || true
echo "=== 4. Check ALL diffs in pvr_bridge_k.c and pvr_drm.c ==="
diff -u /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109/services/server/env/linux/pvr_bridge_k.c /root/build_pvr_115/pvr/services/server/env/linux/pvr_bridge_k.c || true
diff -u /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109/services/server/env/linux/pvr_drm.c /root/build_pvr_115/pvr/services/server/env/linux/pvr_drm.c || true
echo "=== 5. Check ALL diffs in physmem_osmem_linux.c ==="
diff -u /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109/services/server/env/linux/physmem_osmem_linux.c /root/build_pvr_115/pvr/services/server/env/linux/physmem_osmem_linux.c || true
