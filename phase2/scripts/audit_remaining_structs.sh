#!/usr/bin/env bash
set -euo pipefail
HWC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/hwcomposer.mtk_common.so
A15=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko

echo "=== 1. Check all DRM property lookups in DrmModePlane / DrmModeCrtc / DrmModeConnector ==="
llvm-nm-19 -C "$HWC" 2>/dev/null | grep -E "DrmMode(Plane|Crtc|Connector)::" | head -n 40 || true

echo "=== 2. Check A15 vs A16 mtk_drm_get_panel_info (called by 0x4a) ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_get_panel_info "$A16" | head -n 55 || true

echo "=== 3. Check A16 mtk_drm_crtc_getfence_ioctl (0x46) & mtk_drm_crtc_get_sf_fence_ioctl (0x4d) ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_crtc_getfence_ioctl "$A15" | head -n 40 || true
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_crtc_getfence_ioctl "$A16" | head -n 40 || true

echo "=== 4. Check DrmDevice::prepareOverlayPresentFence (which dynamic ioctl?) ==="
llvm-objdump-19 -d --start-address=0xee058 --stop-address=0xee240 "$HWC" | grep -E "mov.*#0x64|movk.*#0xc0|ioctl|getfence" || true

echo "=== 5. Check DrmHrt::fillDispLayer full body 0xfbe80..0xfbf70 ==="
llvm-objdump-19 -d --start-address=0xfbe80 --stop-address=0xfbf70 "$HWC"
