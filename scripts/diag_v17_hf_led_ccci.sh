#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. A15 vs A16 hf_manager_read / hf_manager_write / hf_manager_poll ==="
for ver in stock_a15 stock_a16; do
    echo "----- $ver hf_manager.ko -----"
    ko="$BASE/$ver/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
    for fn in hf_manager_read hf_manager_write hf_manager_poll; do
        echo "  [$fn]"
        llvm-objdump-19 -dr --disassemble-symbols=$fn "$ko" | grep -E 'cmp|mov|mul|udiv|div|bl\t|R_AARCH64_CALL26|sub|add' | head -n 30
    done
done

echo "=== 2. A16 leds-mtk.ko mtk_set_brightness & mt_leds_parse_dt ==="
ko_led="$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/leds-mtk.ko"
llvm-objdump-19 -dr --disassemble-symbols=mtk_set_brightness "$ko_led" | head -n 80
llvm-objdump-19 -dr --disassemble-symbols=mtk_leds_brightness_set "$ko_led" | head -n 80

echo "=== 3. Check A15 vs A16 ccci_util_lib.ko lk_tag_inf_parsing_to_args_table & md_chk_hdr_info_parse ==="
llvm-nm-19 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -iE 'md_img_type|lk_tag|atag|chosen|mdinfo|hdr|rat' | head -n 50
