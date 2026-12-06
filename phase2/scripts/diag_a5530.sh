#!/bin/bash
set -e
echo "=== 1. Disassemble 0xa5530 in libsrv_um.so ==="
llvm-objdump-19 -d --start-address=0xa5530 --stop-address=0xa5720 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so
echo "=== 2. Check m25.1RTM6715691 kernel_compatibility.h and pvr_bridge_k.c mmap ==="
find /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691 -name "kernel_compatibility.h" -o -name "pvr_bridge_k.c"
grep -rn -C 15 "PVRSRV_MMap" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/
echo "=== 3. Check our pvr_vm_flags_clear macro ==="
grep -rn -C 5 "pvr_vm_flags" /root/build_pvr_115/pvr/
