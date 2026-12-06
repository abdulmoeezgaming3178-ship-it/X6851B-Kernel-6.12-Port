#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A16_CM="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko"
A15_CM="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko"

echo "=== A16 cam_mem_ioctl FULL around 0x5b0..0xb80 ==="
llvm-objdump-19 -dr --start-address=0x5b0 --stop-address=0xb80 "$A16_CM" | grep -E "mov\s+w8, #0x49|movk|\[sp, #0x[3-9a]|copy_|cam_mem|0x68|0x58|ldrb|ldr\s|str\s|ldp|stp|bl\s" | head -n 140
