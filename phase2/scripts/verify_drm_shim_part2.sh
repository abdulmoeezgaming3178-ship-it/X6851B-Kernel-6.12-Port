#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
DRM="/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2"

echo "=== 1. Exact strings in A15 mediatek-drm.ko around SKIP_CONFIG, PLANE_ALPHA, ALPHA_CON ==="
python3 - << 'EOF'
d = open("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko", "rb").read()
for pat in [b"SKIP_CONFIG", b"PLANE_ALPHA", b"ALPHA_CON"]:
    pos = 0
    while True:
        idx = d.find(pat, pos)
        if idx < 0: break
        s = idx
        while s > 0 and d[s-1] != 0: s -= 1
        e = d.find(b'\x00', idx)
        print(f"  {pat.decode()} @ {hex(s)}: {d[s:e]!r}")
        pos = idx + 1
EOF

echo "=== 2. Check A16 mtk_drm_bind priv->drm offset ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_bind "$A16" | head -n 50

echo "=== 3. Check A16 mtk_drm_plane.c + mtk_disp_ovl.c usage of alpha and pixel_blend_mode ==="
grep -rn -C 5 "->alpha\|pixel_blend_mode" "$DRM/mtk_drm_plane.c" "$DRM/mtk_disp_ovl.c" | head -n 50

echo "=== 4. Check A16 mtk_drm_get_info_ioctl struct ==="
grep -rn -C 15 "mtk_drm_get_info_ioctl" "$DRM/" | head -n 45

echo "=== 5. Check A16 mtk_drm_crtc_funcs & mtk_plane_funcs struct offsets ==="
grep -n -A 18 "static const struct drm_crtc_funcs mtk_crtc_funcs" "$DRM/mtk_drm_crtc.c"
grep -n -A 18 "static const struct drm_plane_funcs mtk_plane_funcs" "$DRM/mtk_drm_plane.c"
