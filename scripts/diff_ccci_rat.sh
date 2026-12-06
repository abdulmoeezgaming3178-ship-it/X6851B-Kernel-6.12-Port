#!/bin/bash
A15_U="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A16_U="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== A16 ccci_util_lib collect / ccci_util_fo_init / init_module ==="
llvm-nm-19 "$A16_U" | grep " [tT] " | head -n 60
echo "=== A16 set_soc_md_rt_rat_str (full) ==="
llvm-objdump-19 -dr --disassemble-symbols=set_soc_md_rt_rat_str "$A16_U"
