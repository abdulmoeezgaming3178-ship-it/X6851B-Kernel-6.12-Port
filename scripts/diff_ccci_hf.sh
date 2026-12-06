#!/bin/bash
A15_CCCI="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A15_HF="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A16_HF="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A15_SH="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko"
A16_SH="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko"

echo "=== A15 ccci_md_set_boot_data ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_md_set_boot_data "$A15_CCCI"
echo "=== A16 ccci_md_set_boot_data ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_md_set_boot_data "$A16_CCCI"

echo "=== A15 ccci_fsm_ioctl (boot_data caller) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A15_CCCI" | grep -B 20 -A 15 "ccci_md_set_boot_data"
echo "=== A16 ccci_fsm_ioctl (boot_data caller) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -B 20 -A 15 "ccci_md_set_boot_data"

echo "=== A15 hf_manager_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=hf_manager_ioctl "$A15_HF" | head -n 90
echo "=== A16 hf_manager_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=hf_manager_ioctl "$A16_HF" | head -n 90

echo "=== A15 sensorhub ipi_comm_init ==="
llvm-objdump-19 -dr --disassemble-symbols=ipi_comm_init "$A15_SH" | head -n 70
echo "=== A16 sensorhub ipi_comm_init ==="
llvm-objdump-19 -dr --disassemble-symbols=ipi_comm_init "$A16_SH" | head -n 70
