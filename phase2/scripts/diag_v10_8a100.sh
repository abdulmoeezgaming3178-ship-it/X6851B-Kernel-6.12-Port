#!/bin/bash
set -e
echo "=== 1. Disassemble 0x8a100 - 0x8a560 in libsrv_um.so ==="
llvm-objdump-19 -d --start-address=0x8a100 --stop-address=0x8a560 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so
echo "=== 2. Check PVRSRV_MMap in build_pvr_115 ==="
grep -rn -A 55 "^int PVRSRV_MMap" /root/build_pvr_115/pvr/services/server/env/linux/
echo "=== 3. Check PVRSRV_MMap in m25.1RTM6715691 ==="
grep -rn -A 55 "PVRSRV_MMap(" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/module_common.c /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/pvr_drm.c 2>/dev/null || true
