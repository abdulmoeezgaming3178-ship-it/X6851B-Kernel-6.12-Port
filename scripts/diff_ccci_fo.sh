#!/bin/bash
A16_U="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A15_U="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== A16 refs to .bss+0x1534 or .bss+0x15d0 ==="
llvm-objdump-19 -dr "$A16_U" | grep -B 8 -A 8 "\.bss+0x1534\|\.bss+0x15d0" | head -n 90

echo "=== A16 ccci_util_fo_init ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_util_fo_init "$A16_U" | head -n 100

echo "=== A16 collect_lk_boot_arguments / lk_tag_inf_parsing_to_args_table ==="
llvm-nm-19 "$A16_U" | grep -E "lk_|tag|fo_init|boot_arg|modem_info"
