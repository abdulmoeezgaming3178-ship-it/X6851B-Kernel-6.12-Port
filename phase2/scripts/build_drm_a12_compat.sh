#!/bin/bash
set -euo pipefail

SRC="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/drm_a12_compat"
BLD="/root/build_drm_a12_compat"
KDIR="/root/gki612"
OUT="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out"

rm -rf "$BLD"
mkdir -p "$BLD"
cp "$SRC/drm_a12_compat.c" "$SRC/Kbuild" "$BLD/"

echo "=== 1. Building drm_a12_compat.ko against GKI 6.12.38 ==="
make -C "$KDIR" M="$BLD" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules

llvm-strip --strip-debug -o "$OUT/drm_a12_compat.ko" "$BLD/drm_a12_compat.ko"
ls -lh "$OUT/drm_a12_compat.ko"
modinfo "$OUT/drm_a12_compat.ko"

echo "=== 2. Verify UBSAN traps & KCFI hashes ==="
TRAPS=$(llvm-objdump-19 -d "$OUT/drm_a12_compat.ko" | grep -c 'brk.*#0x55' || true)
echo "UBSAN brk count: $TRAPS"
test "$TRAPS" -eq 0

llvm-nm-19 "$OUT/drm_a12_compat.ko" | grep "__kcfi_typeid_" || true
echo "--- Compare drm_ioctl_t KCFI with stock mediatek_drm_v1.ko ---"
llvm-nm-19 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko | grep "__kcfi_typeid_mtk_layering_rule_ioctl"
