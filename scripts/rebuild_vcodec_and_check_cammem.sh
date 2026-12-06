#!/bin/bash
set -e
# 1. Rebuild mtk-vcodec-dec.ko + mtk-vcodec-enc.ko incrementally
bash /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1/build.sh all

# 2. Verify A15 vs A16 cam_mem_ioctl offsets
echo ""
echo "=== A15 camera_mem.ko cam_mem_ioctl ==="
A15_CM=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko
A16_CM=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/camera_mem.ko
llvm-objdump -dr --disassemble-symbols=cam_mem_ioctl "$A15_CM" | grep -E '0x490|0x58|0x68|0x50|0x54|copy_from_user|copy_to_user' | head -n 45
echo "=== A16 camera_mem.ko cam_mem_ioctl ==="
llvm-objdump -dr --disassemble-symbols=cam_mem_ioctl "$A16_CM" | grep -E '0x490|0x58|0x68|0x50|0x54|copy_from_user|copy_to_user' | head -n 45
