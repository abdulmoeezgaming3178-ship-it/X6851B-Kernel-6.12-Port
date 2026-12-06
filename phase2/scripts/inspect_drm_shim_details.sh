#!/bin/bash
set -e
DRM="/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"

echo "=== 1. Check copy_from_user / copy_to_user in layering_rule_start ==="
grep -n -C 8 "copy_from_user\|copy_to_user" "$DRM/mtk_layering_rule_base.c" | tail -n 80

echo "=== 2. Check mtk_drm_private->drm offset in A16 mediatek_drm_v1.ko ==="
grep -n -A 25 "struct mtk_drm_private {" "$DRM/mtk_drm_drv.h"
echo "--- verify in A16 mtk_drm_bind / mtk_drm_get_conn_obj_id_from_idx ---"
llvm-objdump-19 -d --disassemble-symbols=mtk_drm_get_conn_obj_id_from_idx "$A16" | head -n 30

echo "=== 3. Check mtk_drm_crtc_atomic_set_property / get_property ==="
grep -rn -A 20 "atomic_set_property\|atomic_get_property" "$DRM/mtk_drm_crtc.c" "$DRM/mtk_drm_plane.c" | head -n 75

echo "=== 4. Check plane->alpha / pixel_blend_mode handling in A16 mtk_drm_plane.c ==="
grep -rn -C 6 "PLANE_ALPHA\|ALPHA_CON\|->alpha\|pixel_blend_mode" "$DRM/mtk_drm_plane.c" | head -n 50

echo "=== 5. Check exported GKI symbols in Module.symvers.stock612 ==="
python3 - << 'EOF'
want = {
    "drm_property_create_range", "drm_property_create_bool", "drm_object_attach_property",
    "platform_bus_type", "bus_find_device", "bus_find_device_by_name", "driver_find_device",
    "drm_dev_put", "drm_dev_get", "drm_ioctl", "drm_atomic_set_property",
    "of_find_node_by_path", "of_find_device_by_node", "put_device",
    "__arch_copy_from_user", "__arch_copy_to_user", "_copy_from_user", "_copy_to_user",
    "vm_mmap", "vm_munmap",
}
with open("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612") as f:
    for l in f:
        p = l.strip().split('\t')
        if len(p) >= 2 and p[1] in want:
            print("  EXPORT:", p[0], p[1], p[2])
EOF
