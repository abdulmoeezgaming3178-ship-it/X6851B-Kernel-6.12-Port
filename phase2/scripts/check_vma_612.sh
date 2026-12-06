#!/bin/bash
set -e
echo "=== 1. Check remap_pfn_range_notrack in gki612/mm/memory.c ==="
nl -ba /root/gki612/mm/memory.c | sed -n '2660,2750p'
echo "=== 2. Check pvr_vm_flags_* in build_pvr_115 vs m25.1 ==="
grep -rn "pvr_vm_flags" /root/build_pvr_115/pvr/services/server/env/linux/
echo "--- m25.1 ---"
grep -rn -A 6 "pvr_vm_flags" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/kernel_compatibility.h
echo "=== 3. Check ALL mmap() calls in build_pvr_115 ==="
grep -rn "OSMMapPMRGeneric\|PMRMMapPMR\|remap_pfn_range" /root/build_pvr_115/pvr/services/server/env/linux/
echo "=== 4. Check kernel_compatibility.h in build_pvr_115 for vm_flags ==="
grep -rn -C 5 "vm_flags" /root/build_pvr_115/pvr/services/server/env/linux/kernel_compatibility.h /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c /root/build_pvr_115/pvr/services/server/env/linux/pvr_bridge_k.c
