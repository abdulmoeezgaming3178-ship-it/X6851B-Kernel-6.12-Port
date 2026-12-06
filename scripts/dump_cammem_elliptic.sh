#!/bin/bash
A16_MOD=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules
echo "=== 1. camera_mem.ko symbols & cam_mem_open ==="
llvm-nm "$A16_MOD/camera_mem.ko" | grep -iE 'open|ioctl|fops|mem' | head -n 30
llvm-objdump -dr --disassemble-symbols=cam_mem_open "$A16_MOD/camera_mem.ko" 2>/dev/null | head -n 45

echo ""
echo "=== 2. elliptic-ultrasound.ko elliptic_driver_cleanup ==="
llvm-objdump -dr --disassemble-symbols=elliptic_driver_cleanup "$A16_MOD/elliptic-ultrasound.ko" 2>/dev/null
