#!/bin/bash
set -e
echo "=== 1. Disassemble RGXCreateDeviceMemContext around 0x895fc ==="
llvm-objdump-19 -d --start-address=0x894e0 --stop-address=0x89640 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so
echo "=== 2. Check pvr_drm_fops and PVRSRV_MMap in build_pvr_115 ==="
grep -rn -C 15 "pvr_drm_fops\|PVRSRV_MMap\|\.mmap\s*=" /root/build_pvr_115/pvr/services/server/env/linux/
echo "=== 3. Check m25.1RTM6715691 pvr_drm_fops and PVRSRV_MMap ==="
grep -rn -C 15 "pvr_drm_fops\|PVRSRV_MMap" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/
echo "=== 4. Check our pmr_os.c lines 515-590 ==="
nl -ba /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c | sed -n '515,595p'
