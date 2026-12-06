#!/bin/bash
set -e
KO="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out/drm_a12_compat.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"

echo "=== 1. Check KCFI typeids in drm_a12_compat.ko (prologue words & blr checks) ==="
llvm-objdump-19 -d "$KO" | grep -B 4 -E "<a12_mtk_layering_rule_ioctl>|<a12_crtc_set_property>|<a12_crtc_get_property>|<a12_plane_set_property>|<a12_plane_get_property>|blr\s"

echo "=== 2. Check KCFI prologue words in stock A16 mediatek_drm_v1.ko ==="
llvm-objdump-19 -d --start-address=0x14ed24 --stop-address=0x14ed34 "$A16"
llvm-objdump-19 -d --start-address=0xeec00 --stop-address=0xeec10 "$A16"
llvm-objdump-19 -d --start-address=0xeee68 --stop-address=0xeee78 "$A16"

echo "=== 3. Check KCFI prologue of mtk_drm_crtc_set_property & get_property in A16 ==="
for fn in mtk_drm_crtc_set_property mtk_drm_crtc_get_property; do
  ADDR=$(llvm-nm-19 "$A16" | awk -v f="$fn" '$3==f{print "0x"$1}')
  echo "$fn @ $ADDR"
  if [ -n "$ADDR" ]; then
    llvm-objdump-19 -d --start-address=$(python3 -c "print(hex(int('$ADDR',16)-8))") --stop-address=$(python3 -c "print(hex(int('$ADDR',16)+8))") "$A16"
  fi
done
