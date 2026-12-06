#!/bin/bash
A15_CM=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko
A16_CM=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko

echo "=== A16 cam_mem_ioctl 0x450..0x920 (cmd dispatch + field offsets) ==="
llvm-objdump -dr --start-address=0x450 --stop-address=0x680 "$A16_CM"
echo "=== A16 cam_mem_ioctl 0x680..0x980 ==="
llvm-objdump -dr --start-address=0x680 --stop-address=0x980 "$A16_CM"
echo "=== A16 cam_mem_ioctl 0x980..0xc80 ==="
llvm-objdump -dr --start-address=0x980 --stop-address=0xc80 "$A16_CM"
