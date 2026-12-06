#!/bin/bash
set -e
echo "=== 1. Disassemble libsrv_um.so around 0x8a550 and 0x895fc ==="
llvm-objdump-19 -d --start-address=0x8a510 --stop-address=0x8a580 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so
echo "=== 2. Check our patches in pmr_os.c and osfunc.c ==="
grep -rn -C 15 "remap_pfn_range\|vmf_insert\|vm_insert\|VM_PFNMAP\|VM_MIXEDMAP" /root/build_pvr_115/pvr/services/server/env/linux/
echo "=== 3. Check how m25.1RTM6715691 does mmap / pmr_os / osfunc on Linux 6.12 ==="
M25="/root/gpu_src/m25_1"
if [ ! -d "$M25" ]; then
  M25=$(find /root /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port -maxdepth 4 -name "pmr_os.c" 2>/dev/null | head -n 5)
  echo "Found pmr_os.c files:"
  echo "$M25"
fi
find /root -name "pmr_os.c" -o -name "mmap.c" 2>/dev/null | head -n 20
