#!/bin/bash
A15_U="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A16_U="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== A15 ccci_util_lib DT property strings ==="
strings "$A15_U" | grep -E "^(ccci|mediatek|md1|atag)," | sort -u
echo "=== A16 ccci_util_lib DT property strings ==="
strings "$A16_U" | grep -E "^(ccci|mediatek|md1|atag)," | sort -u

echo "=== A16 ccci_util_lib lk_tag / modem_info funcs ==="
llvm-nm-19 "$A16_U" | grep -i -E "lk_|tag|modem_info|parse|img_type|rat|atag|dts|fo_" | head -n 60
echo "=== A15 ccci_util_lib lk_tag / modem_info funcs ==="
llvm-nm-19 "$A15_U" | grep -i -E "lk_|tag|modem_info|parse|img_type|rat|atag|dts|fo_" | head -n 60
