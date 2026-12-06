#!/bin/bash
set -e
DRM="/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2"
echo "=== 1. mtk_layering_rule_base.c around debug_mode (3840-3970) ==="
nl -ba "$DRM/mtk_layering_rule_base.c" | sed -n '3840,3970p'
echo "=== 2. mtk_layering_rule_base.c around mtk_layering_rule_ioctl (5650-5735) ==="
nl -ba "$DRM/mtk_layering_rule_base.c" | sed -n '5650,5735p'
echo "=== 3. Check mtk_layering_rule_base.c around layering_rule_start signature ==="
grep -n -A 25 "layering_rule_start(" "$DRM/mtk_layering_rule_base.c" | head -n 45
