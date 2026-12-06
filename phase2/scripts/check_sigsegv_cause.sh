#!/bin/bash
set -e
echo "=== 1. Check VM_FAULT_SIGSEGV in gki612/mm/memory.c ==="
grep -n -C 8 "VM_FAULT_SIGSEGV" /root/gki612/mm/memory.c
echo "=== 2. Check our pmr_os.c _OSMMapPMR + OSMMapPMRGeneric FULL diff vs m25.1 ==="
grep -n -C 15 "vm_flags_set\|vm_get_page_prot\|remap_pfn_range\|pbValid\|bUseVMInsertPage\|bUseMixedMap" /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c
echo "=== 3. Check physmem_osmem_linux.c in m25.1 at KERNEL_VERSION(6, ...) ==="
nl -ba /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/physmem_osmem_linux.c | sed -n '1735,1770p'
nl -ba /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/physmem_osmem_linux.c | sed -n '4690,4725p'
echo "=== 4. Check kernel_compatibility.h in m25.1 around line 240-320 ==="
nl -ba /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/kernel/drivers/staging/imgtec/kernel_compatibility.h | sed -n '240,340p'
