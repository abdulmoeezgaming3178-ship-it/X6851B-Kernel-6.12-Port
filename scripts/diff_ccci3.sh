#!/bin/bash
A15_CCCI="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

echo "=== A15 ccci_fsm_ioctl (full call list) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A15_CCCI" | grep -E "CALL26|mov.*0x43|cmp.*0x43" | head -n 60
echo "=== A16 ccci_fsm_ioctl (full call list) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -E "CALL26|mov.*0x43|cmp.*0x43" | head -n 60

echo "=== A15 ccci_fsm_ioctl around ccci_md_set_boot_data ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A15_CCCI" | grep -B 30 -A 15 "ccci_md_set_boot_data"
echo "=== A16 ccci_fsm_ioctl around ccci_md_set_boot_data ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -B 30 -A 15 "ccci_md_set_boot_data"

echo "=== A16 ccci_fsm_ioctl strings/calls around SET_BOOT_DATA ==="
llvm-objdump-19 -dr "$A16_CCCI" | grep -B 20 -A 15 "set_soc_md_rt_rat_by_idx" | head -n 50
