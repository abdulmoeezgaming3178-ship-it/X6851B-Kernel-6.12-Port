#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. A15 nt37703a lcm_setbacklight_cmdq ==="
llvm-objdump-19 -dr --disassemble-symbols=lcm_setbacklight_cmdq \
  "$BASE/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/nt37703a_fhdp_dsi_vdo_tm_tm_120hz_x6851.ko" | head -n 80

echo "=== 2. A16 nt37703a lcm_setbacklight_cmdq ==="
llvm-objdump-19 -dr --disassemble-symbols=lcm_setbacklight_cmdq \
  "$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/nt37703a_fhdp_dsi_vdo_tm_tm_120hz_x6851.ko" | head -n 80

echo "=== 3. A16 leds-mtk.ko symbols & brightness mapping ==="
llvm-nm-19 "$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/leds-mtk.ko" | grep -E ' [tT] ' | head -n 40
llvm-objdump-19 -dr --disassemble-symbols=mt_leds_brightness_set \
  "$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/leds-mtk.ko" 2>/dev/null | head -n 90 || true

echo "=== 4. A16 ccci_md_set_boot_data with RELOCS ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_md_set_boot_data \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko" | grep -E 'bl\t|R_AARCH64|cbz|tbnz|cmp|adrp' | head -n 90

echo "=== 5. A16 ccci_util_lib.ko get_md_img_type with RELOCS ==="
llvm-objdump-19 -dr --disassemble-symbols=get_md_img_type \
  "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
