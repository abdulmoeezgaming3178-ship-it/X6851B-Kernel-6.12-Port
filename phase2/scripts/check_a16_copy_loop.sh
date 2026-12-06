#!/bin/bash
set -e
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
echo "=== 1. A16 layering_rule_start 0x14efd0 - 0x14f0b8 ==="
llvm-objdump-19 -dr --start-address=0x14efd0 --stop-address=0x14f0b8 "$A16"
echo "=== 2. A16 _inline_copy_from_user / _inline_copy_to_user ==="
llvm-nm-19 "$A16" | grep "copy_.*_user" || true
llvm-objdump-19 -dr --start-address=0x15bbc8 --stop-address=0x15bc50 "$A16"
echo "=== 3. Check if A16 layering_rule_start calls _copy_to_user ==="
llvm-objdump-19 -dr --start-address=0x14ed90 --stop-address=0x155c10 "$A16" | grep -B 6 -A 3 "copy_to_user"
echo "=== 4. Check what mmap/vma/mm functions ARE exported in Module.symvers.stock612 ==="
python3 - << 'EOF'
with open("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612") as f:
    for l in f:
        p = l.strip().split('\t')
        if len(p) >= 2 and any(k in p[1] for k in ["mmap", "munmap", "copy_from_user", "copy_to_user", "uaccess", "kprobe", "ftrace"]):
            print(" ", p[0], p[1], p[2])
EOF
