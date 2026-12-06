#!/bin/bash
V17_MOD=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/vendor_dlkm_stage/lib/modules
NEW_DRM=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out/drm_a12_compat.ko
NEW_DEC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1/mtk-vcodec-dec.ko
NEW_ENC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1/mtk-vcodec-enc.ko

echo "=== OLD depends ==="
modinfo "$V17_MOD/drm_a12_compat.ko" | grep -E 'filename|depends'
modinfo "$V17_MOD/mtk-vcodec-dec.ko" | grep -E 'filename|depends'
modinfo "$V17_MOD/mtk-vcodec-enc.ko" | grep -E 'filename|depends'

echo "=== NEW depends ==="
modinfo "$NEW_DRM" | grep -E 'filename|depends'
modinfo "$NEW_DEC" | grep -E 'filename|depends'
modinfo "$NEW_ENC" | grep -E 'filename|depends'

echo "=== v17 modules.dep entries ==="
grep -E '^(drm_a12_compat|mtk-vcodec-dec|mtk-vcodec-enc)\.ko:' "$V17_MOD/modules.dep"

echo "=== v17 modules.load order for vcp / vcodec / vcu ==="
grep -nE 'vcp|vcodec|vcu|slbc|emi|smi' "$V17_MOD/modules.load" | head -n 30
