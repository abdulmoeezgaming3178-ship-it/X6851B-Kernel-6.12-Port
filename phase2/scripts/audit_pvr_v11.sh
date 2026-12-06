#!/bin/bash
set -e
echo "=== 1. ALL vm_flags / VM_MAY* in build_pvr_115 ==="
grep -rn "VM_MAY\|vm_flags" /root/build_pvr_115/pvr/services/server/env/linux/
echo "=== 2. ALL file_operations in build_pvr_115 ==="
grep -rn -A 12 "struct file_operations" /root/build_pvr_115/pvr/services/server/env/linux/
echo "=== 3. Check physmem_dmabuf.c mmap in build_pvr_115 ==="
grep -rn -C 15 "DmaBufOpsMMap" /root/build_pvr_115/pvr/services/server/env/linux/physmem_dmabuf.c
echo "=== 4. Check fop_flags in m25.1RTM6715691 ==="
grep -rn "fop_flags" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/
echo "=== 5. Check pvr_sync_ioctl / sync fops in m25.1RTM6715691 ==="
grep -rn -A 12 "struct file_operations" /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/
