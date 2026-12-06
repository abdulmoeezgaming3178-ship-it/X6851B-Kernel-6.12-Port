#!/usr/bin/env bash
set -euo pipefail
RTM="/root/build_pvr_115/pvr"

echo "=== pvr_procfs.c + pvr_drm.c + pvr_platform_drv.c + pvr_ion_stats.c errors ==="
grep "error:" /root/pvr_pass3.log | grep -E "pvr_procfs|pvr_drm|pvr_platform_drv|pvr_ion_stats|env_connection|physmem_|osfunc|pmr_os|pvr_debug" | sort -u

echo ""
echo "=== mtk_mfgsys.c top 65 lines ==="
sed -n '1,65p' "$RTM/services/system/volcanic/rgx_mtk/mt6855/mtk_mfgsys.c"

echo ""
echo "=== config_kernel_user_mt6855.h ION/DRM/SYNC/MTK defines ==="
grep -n -E 'ION|MTK|GPUFREQ|DRM|DMABUF|SYNC|TRACE' "$RTM/include/config_kernel_user_mt6855.h" || true
