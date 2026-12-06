#!/bin/bash
echo "=== libhfmanager.so ALL symbols ==="
llvm-nm-19 -D "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libhfmanager.so" | grep -i "HfManager"
echo "=== libhfmanager.so ALL ioctl commands ==="
llvm-objdump-19 -d "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libhfmanager.so" | grep -E "610[0-9a-f]|630[0-9a-f]|c044|4044|8044|bl.*<ioctl|bl.*<read|bl.*<write" | head -n 90
echo "=== A16 hf_manager.ko read/write sizes & ioctl cmds ==="
llvm-objdump-19 -d --disassemble-symbols=hf_manager_read "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
llvm-objdump-19 -d --disassemble-symbols=hf_manager_write "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
echo "=== A15 hf_manager.ko read/write sizes ==="
llvm-objdump-19 -d --disassemble-symbols=hf_manager_read "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
llvm-objdump-19 -d --disassemble-symbols=hf_manager_write "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
