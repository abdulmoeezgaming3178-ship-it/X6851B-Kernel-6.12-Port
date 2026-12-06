#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A16_CM="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko"
A15_CM="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko"

echo "=== A16 cam_mem_ioctl ALL cmd comparisons & struct field accesses ==="
llvm-objdump-19 -dr --disassemble-symbols=cam_mem_ioctl "$A16_CM" | grep -E "mov\s+w8, #0x49|movk\s+w8|\[sp, #0x[3-9]|#0x68|#0x58|copy_from_user|copy_to_user|cam_mem_ioctl>:" | head -n 120
echo ""
echo "=== A15 cam_mem_ioctl ALL cmd comparisons & struct field accesses ==="
llvm-objdump-19 -dr --disassemble-symbols=cam_mem_ioctl "$A15_CM" | grep -E "mov\s+w8, #0x49|movk\s+w8|\[sp, #0x[5-9a]|#0x68|#0x58|copy_from_user|copy_to_user|cam_mem_ioctl>:" | head -n 120
