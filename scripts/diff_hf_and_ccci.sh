#!/bin/bash
echo "=== libhfmanager.so ioctls ==="
llvm-objdump-19 -dr "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libhfmanager.so" | grep -B 8 "bl.*<ioctl" | head -n 120

echo "=== A16 ccci_fsm_ioctl path to 0x24464 (0x4040432f) ==="
llvm-objdump-19 -d --start-address=0x23668 --stop-address=0x23700 "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
echo "--- branch tree around 0x23d6c..0x24470 ---"
llvm-objdump-19 -d --start-address=0x23d6c --stop-address=0x23e40 "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
echo "--- 0x23f50..0x23fb0 ---"
llvm-objdump-19 -d --start-address=0x23f50 --stop-address=0x23fb0 "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
echo "--- 0x24450..0x24478 ---"
llvm-objdump-19 -d --start-address=0x24450 --stop-address=0x24478 "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
