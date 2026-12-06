#!/bin/bash
set -e
cd /root/gpu_src/mtk_gpu_hdrs
git remote -v
git branch -a
git sparse-checkout list
echo "=== Checking out drivers/gpu/drm/mediatek/mediatek_v2 ==="
git sparse-checkout add drivers/gpu/drm/mediatek/mediatek_v2
ls -la drivers/gpu/drm/mediatek/mediatek_v2 | head -n 40
echo "=== Checking git log on drivers/gpu/drm/mediatek/ ==="
git log -n 20 --oneline -- drivers/gpu/drm/mediatek/ include/uapi/drm/mediatek_drm.h || true
