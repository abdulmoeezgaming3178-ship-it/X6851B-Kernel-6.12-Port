#!/bin/bash
set -e
echo "=== 1. Our pmr_os.c lines 180-270 and 450-590 ==="
nl -ba /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c | sed -n '180,275p'
echo "---"
nl -ba /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c | sed -n '450,595p'
echo "=== 2. m25.1RTM6715691 pmr_os.c lines 330-425 ==="
nl -ba /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/pmr_os.c | sed -n '330,425p'
echo "=== 3. Check our pmr_os.c fault handler / MMapVMAOpen / vma ops ==="
nl -ba /root/build_pvr_115/pvr/services/server/env/linux/pmr_os.c | sed -n '1,180p'
