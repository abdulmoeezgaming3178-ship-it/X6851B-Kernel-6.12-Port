#!/bin/bash
echo "=== libhfmanager.so getSensorInfo (0x4688..0x47e8) ==="
llvm-objdump-19 -dr --start-address=0x4688 --stop-address=0x47e8 "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libhfmanager.so"

echo "=== A16 hf_manager.ko .init.text cdev/misc registration ==="
llvm-objdump-19 -dr -j .init.text "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | grep -B 4 -A 2 "CALL26.*cdev\|CALL26.*misc\|CALL26.*device_create\|hf_manager_fops"
