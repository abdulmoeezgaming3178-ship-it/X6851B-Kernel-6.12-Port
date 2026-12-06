#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
DRM="/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2"

echo "=== 1. Check DRM_OBJECT_MAX_PROPERTY in gki612 ==="
grep -rn "DRM_OBJECT_MAX_PROPERTY" /root/gki612/include/drm/

echo "=== 2. Check A15 sizeof(drm_mtk_layer_config) in layering_rule_start (around 0xf4000-0xf4200) ==="
llvm-objdump-19 -dr --start-address=0xf4000 --stop-address=0xf4160 "$A15"

echo "=== 3. Check A16 atomic_set_property for crtc and plane in mtk_gpu_hdrs ==="
grep -rn -A 25 "atomic_set_property(" "$DRM/mtk_drm_crtc.c" "$DRM/mtk_drm_plane.c"

echo "=== 4. Check A16 drm_ioctl_t KCFI typeid vs gki612 ==="
llvm-nm-19 "$A16" | grep -E "__kcfi_typeid_.*(layering_rule|atomic_set_property|get_info)" || true

echo "=== 5. Check exported GKI symbols we would need ==="
grep -E "\t(drm_property_create_range|drm_property_create_bool|drm_object_attach_property|platform_bus_type|bus_find_device|bus_find_device_by_name|class_find_device|drm_dev_put|drm_dev_get)\t" /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612
