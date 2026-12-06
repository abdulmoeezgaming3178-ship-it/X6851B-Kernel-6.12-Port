#!/bin/bash
set -e
cd /root/gpu_src/rama_gpufreq
git remote -v
git branch -a
git log -n 25 --oneline
echo "=== Checking commits touching drm/mediatek or mediatek_drm.h ==="
git log --oneline -- drivers/gpu/drm/mediatek include/uapi/drm/mediatek_drm.h | head -n 40
