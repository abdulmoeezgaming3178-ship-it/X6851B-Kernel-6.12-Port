#!/usr/bin/env bash
set -euo pipefail
A15=$(find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15 -name 'mediatek-drm.ko' -o -name 'mediatek_drm*.ko' 2>/dev/null | head -n 1)
echo "A15 DRM ko: $A15"
if [ -n "$A15" ]; then
  echo "=== A15 layering_rule symbols ==="
  llvm-nm-19 "$A15" | grep -E "layering_rule|disp_info" | head -n 40
  echo "=== A15 mtk_layering_rule_ioctl ==="
  llvm-objdump-19 -dr --disassemble-symbols=mtk_layering_rule_ioctl "$A15" || true
  echo "=== A15 layering_rule_start first 140 insns ==="
  ADDR=$(llvm-nm-19 "$A15" | awk '$3=="layering_rule_start"{print "0x"$1}')
  if [ -n "$ADDR" ]; then
    END=$(printf "0x%x" $((ADDR + 0x260)))
    llvm-objdump-19 -dr --start-address="$ADDR" --stop-address="$END" "$A15"
  fi
fi

echo "=== Check ALL check_disp_info & set_disp_info in A16 mediatek_drm_v1.ko ==="
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko
llvm-objdump-19 -dr --start-address=0x14efe4 --stop-address=0x14f310 "$A16"
