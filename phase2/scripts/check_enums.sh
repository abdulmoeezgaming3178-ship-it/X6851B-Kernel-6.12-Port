#!/usr/bin/env bash
set -euo pipefail
HDR=/root/gpu_src/mtk_gpu_hdrs/include/uapi/drm/mediatek_drm.h
echo "=== MTK_DRM_SESSION_MODE & MTK_LAYERING_CAPS in A16 header ==="
grep -n -A 15 "enum MTK_DRM_SESSION_MODE" "$HDR" || true
grep -n -A 35 "enum MTK_LAYERING_CAPS" "$HDR" || true
grep -n -A 25 "struct drm_mtk_gem_submit" "$HDR" || true
echo "=== Check A15 mtk_drm_session_create_ioctl / set_ddp_mode session modes ==="
grep -n -A 12 "enum drm_mtk_session_mode" "$HDR" || grep -n -C 5 "MTK_DRM_SESSION_NUM" "$HDR" || true
