#!/bin/bash
set -e
echo "=== 1. Check vm_mmap / vm_munmap / drm_ exports in Module.symvers.stock612 ==="
python3 - << 'EOF'
with open("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612") as f:
    for l in f:
        p = l.strip().split('\t')
        if len(p) >= 2:
            n = p[1]
            if any(k in n for k in ["vm_mmap", "vm_munmap", "do_mmap", "drm_property_create", "drm_object_attach", "drm_mode_object"]):
                print(" ", p[0], p[1], p[2])
EOF

echo "=== 2. Check A16 mediatek_drm_v1.ko _copy_layer_info_from_disp (check mml_cfg copy_from_user & sizeof) ==="
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
llvm-objdump-19 -dr --start-address=0x155700 --stop-address=0x155b30 "$A16" | grep -B 4 -A 4 "vzalloc\|_inline_copy_from_user\|_inline_copy_to_user\|0x48\|0x120\|0x180" | head -n 60

echo "=== 3. Check ALL callers of _inline_copy_from_user inside layering_rule_start (0x14ed90..0x155c10) ==="
llvm-objdump-19 -dr --start-address=0x14ed90 --stop-address=0x155c10 "$A16" | grep -B 12 -A 3 "bl.*_inline_copy_from_user\|bl.*_inline_copy_to_user"

echo "=== 4. Check A16 mtk_drm_crtc_funcs & mtk_plane_funcs symbols and KCFI typeids ==="
llvm-nm-19 "$A16" | grep -E "mtk_crtc_funcs|mtk_plane_funcs|atomic_set_property|atomic_get_property|mtk_drm_driver" | head -n 40
