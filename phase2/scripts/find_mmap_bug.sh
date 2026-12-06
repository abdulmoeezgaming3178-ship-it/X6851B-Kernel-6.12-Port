#!/bin/bash
set -e
echo "=== 1. Find PVRSRV_MMap implementation in build_pvr_115 ==="
grep -rn "PVRSRV_MMap" /root/build_pvr_115/pvr/services/server/env/linux/
echo "=== 2. Read pvr_drm_fops and surrounding in pvr_drm.c ==="
nl -ba /root/build_pvr_115/pvr/services/server/env/linux/pvr_drm.c | sed -n '450,550p'
echo "=== 3. Read mmap.c / module_common.c PVRSRV_MMap ==="
MMAP_FILE=$(grep -rl "PVRSRV_MMap(" /root/build_pvr_115/pvr/services/server/env/linux/ | grep -v "\.h$" | head -n 1)
echo "MMAP_FILE=$MMAP_FILE"
if [ -n "$MMAP_FILE" ]; then
  grep -n -A 60 "PVRSRV_MMap(" "$MMAP_FILE"
fi
echo "=== 4. Check remap_pfn_range in Linux 6.12 mm/memory.c ==="
grep -n -A 45 "^int remap_pfn_range(" /root/gki612/mm/memory.c
grep -n -A 45 "int remap_pfn_range_notrack(" /root/gki612/mm/memory.c
echo "=== 5. Check our pmr_os.c lines 333-460 ==="
nl -ba /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c | sed -n '333,460p'
