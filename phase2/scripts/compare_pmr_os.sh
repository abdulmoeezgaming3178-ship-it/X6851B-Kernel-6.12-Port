#!/bin/bash
set -e
echo "=== 1. Our pmr_os.c (_OSMMapPMR and OSMMapPMRGeneric) ==="
nl -ba /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c | sed -n '250,590p'
echo "=== 2. m25.1RTM6715691 pmr_os.c (vm_insert/remap/vmf_insert/VM_MIXEDMAP/VM_PFNMAP) ==="
grep -rn -C 12 "remap_pfn_range\|vm_insert_page\|vmf_insert\|VM_MIXEDMAP\|VM_PFNMAP\|VM_IO\|MMapVMA" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/pmr_os.c
echo "=== 3. m25.1RTM6715691 osfunc.c (vm_insert/remap/vmf_insert/VM_MIXEDMAP/VM_PFNMAP) ==="
grep -rn -C 12 "remap_pfn_range\|vm_insert_page\|vmf_insert\|VM_MIXEDMAP\|VM_PFNMAP" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/osfunc.c
