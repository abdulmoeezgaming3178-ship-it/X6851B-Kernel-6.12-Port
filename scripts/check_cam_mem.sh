#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A16_CM=$(find "$BASE/stock_a16" -name "camera_mem.ko" | head -n 1)
A15_CM=$(find "$BASE/stock_a15" -name "camera_mem.ko" | head -n 1)
echo "A16_CM=$A16_CM"
echo "A15_CM=$A15_CM"
echo "=== A16 cam_mem_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=cam_mem_ioctl "$A16_CM" | head -n 120
echo "=== A15 cam_mem_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=cam_mem_ioctl "$A15_CM" | head -n 120
