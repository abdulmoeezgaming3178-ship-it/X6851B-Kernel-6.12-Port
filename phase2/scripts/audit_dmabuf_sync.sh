#!/bin/bash
set -e
echo "=== 1. Our diff on physmem_dmabuf.c ==="
diff -u /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109/services/server/env/linux/physmem_dmabuf.c /root/build_pvr_115/pvr/services/server/env/linux/physmem_dmabuf.c || true
echo "=== 2. Check dma_resv / dma_fence / sync_file in m25.1 KERNEL_VERSION(5,15..6,12) ==="
grep -rn "KERNEL_VERSION(5, 1[5-9]\|KERNEL_VERSION(6," /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/physmem_dmabuf.c /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/pvr_sync* /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/kernel/drivers/staging/imgtec/pvr_fence* 2>/dev/null || true
echo "=== 3. Check dma_buf_vmap / dma_buf_map_attachment in our physmem_dmabuf.c ==="
grep -rn -C 4 "dma_buf_vmap\|dma_buf_vunmap\|dma_buf_map_attachment\|dma_buf_unmap_attachment\|dma_resv" /root/build_pvr_115/pvr/services/server/env/linux/physmem_dmabuf.c
