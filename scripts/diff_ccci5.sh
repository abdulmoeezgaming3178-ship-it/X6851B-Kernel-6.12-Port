#!/bin/bash
A15_CCCI="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

echo "=== A15 ALL bl to ccci_md_set_boot_data ==="
llvm-objdump-19 -dr "$A15_CCCI" | grep -B 35 -A 15 "bl.*<ccci_md_set_boot_data>"
echo "=== A16 ALL bl to ccci_md_set_boot_data ==="
llvm-objdump-19 -dr "$A16_CCCI" | grep -B 35 -A 15 "bl.*<ccci_md_set_boot_data>"

echo "=== A15 ioctl functions ==="
llvm-nm-19 "$A15_CCCI" | grep -i ioctl
echo "=== A16 ioctl functions ==="
llvm-nm-19 "$A16_CCCI" | grep -i ioctl
