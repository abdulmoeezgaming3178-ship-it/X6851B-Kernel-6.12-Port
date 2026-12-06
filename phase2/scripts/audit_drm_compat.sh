#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"

echo "=== 1. Check A15 sizeof(drm_mtk_layer_config) ==="
llvm-objdump-19 -dr --start-address=0xf3d40 --stop-address=0xf4080 "$A15" | grep -B 3 -A 5 "copy_from_user\|__kmalloc\|layer_config\|0x3c\|0x40\|0x48" | head -n 45
echo "--- A16 copy_from_user for input_config ---"
grep -n -C 12 "copy_from_user" /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/mtk_layering_rule_base.c | head -n 45

echo "=== 2. Check Transsion/custom symbols in stock A16 mediatek_drm_v1.ko ==="
llvm-nm-19 "$A16" | grep -iE "tran|x6851|infinix|spr|lhbm|hbm|fingerprint|fod|aod" | head -n 40

echo "=== 3. Check ALL exports of stock A16 mediatek_drm_v1.ko that are imported by OTHER modules ==="
python3 - << 'EOF'
import os, subprocess

A16_DRM = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
# Get all exported symbols of mediatek_drm_v1.ko
out = subprocess.check_output(["llvm-nm-19", A16_DRM]).decode()
exports = set()
for l in out.splitlines():
    parts = l.split()
    if len(parts) == 3 and parts[2].startswith("__ksymtab_"):
        exports.add(parts[2][len("__ksymtab_"):])
print(f"Total exports in stock A16 mediatek_drm_v1.ko: {len(exports)}")

# Check which modules in v7 vendor_boot + v12 vendor_dlkm import any of them
dirs = [
    "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules",
    "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v12/_work/vendor_dlkm_stage/lib/modules",
]
used = {}
for d in dirs:
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".ko") or fn == "mediatek_drm_v1.ko":
            continue
        p = os.path.join(d, fn)
        u = subprocess.check_output(["llvm-nm-19", "-u", p]).decode()
        for l in u.splitlines():
            parts = l.split()
            if len(parts) >= 2 and parts[-1] in exports:
                used.setdefault(parts[-1], []).append(fn)
print(f"Exports actually imported by other modules ({len(used)}):")
for sym, mods in sorted(used.items()):
    print(f"  {sym}: {', '.join(mods)}")
EOF
