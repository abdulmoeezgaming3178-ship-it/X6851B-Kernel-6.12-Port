#!/usr/bin/env bash
set -e
RTM="/root/build_pvr_115/pvr"

echo "=== 1. A15 pvrsrvkm_mt6855.ko undefined dma/ion/gpufreq/ged symbols ==="
llvm-nm-19 -u /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/pvrsrvkm_mt6855.ko | grep -iE 'ion|dma_heap|dma_buf|gpufreq|ged|mtk_gpu'

echo ""
echo "=== 2. osfunc.c vm_flags ==="
sed -n '1598,1638p' "$RTM/services/server/env/linux/osfunc.c"

echo ""
echo "=== 3. pmr_os.c vm_flags ==="
sed -n '445,470p' "$RTM/services/server/env/linux/pmr_os.c"
echo "---"
sed -n '532,550p' "$RTM/services/server/env/linux/pmr_os.c"

echo ""
echo "=== 4. physmem_dmabuf.c dma_buf_map / map_attachment / vmap ==="
grep -n -C 4 'dma_buf_map\|dma_buf_vmap\|dma_buf_vunmap\|dma_buf_unmap_attachment\|dma_buf_export\|dma_resv' "$RTM/services/server/env/linux/physmem_dmabuf.c" | head -n 90

echo ""
echo "=== 5. physmem_osmem_linux.c register_shrinker ==="
sed -n '595,665p' "$RTM/services/server/env/linux/physmem_osmem_linux.c"

echo ""
echo "=== 6. pvr_platform_drv.c remove & pvr_drm.c DRM_UNLOCKED ==="
sed -n '275,310p' "$RTM/services/server/env/linux/pvr_platform_drv.c"
sed -n '255,280p' "$RTM/services/server/env/linux/pvr_drm.c"

echo ""
echo "=== 7. env_connection.h & pvr_ion_stats.c around ion.h ==="
sed -n '50,80p' "$RTM/services/server/env/linux/env_connection.h"
sed -n '45,75p' "$RTM/services/server/env/linux/pvr_ion_stats.c"
