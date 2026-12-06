#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A15_VCU="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"
A16_ELL="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko"
A16_SCP=$(find "$BASE/stock_a16" -name "scp.ko" | head -n 1)
A15_SCP=$(find "$BASE/stock_a15" -name "scp.ko" | head -n 1)
A16_TNEK="$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/tnek.ko"
A15_CCCI="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== 1. A15 VCU_SET_OBJECT (0x3290..0x3340) ==="
llvm-objdump-19 -dr --start-address=0x3290 --stop-address=0x3340 "$A15_VCU"

echo ""
echo "=== 2. A16 elliptic_data_io_write (IPI OUT ID) & scp.ko IPI counts ==="
llvm-objdump-19 -dr --disassemble-symbols=elliptic_data_io_write "$A16_ELL" | head -n 90
echo "A16_SCP=$A16_SCP"
echo "A15_SCP=$A15_SCP"
llvm-nm-19 "$A16_SCP" | grep -iE "ipi_table|ipidev|ipi_count|scp_mbox" | head -n 30
echo "--- A16 vs A15 scp_ipi_table sizes ---"
llvm-nm-19 -S "$A16_SCP" | grep -iE "ipi|mbox" | head -n 30
llvm-nm-19 -S "$A15_SCP" | grep -iE "ipi|mbox" | head -n 30

echo ""
echo "=== 3. A16 tnek_wake_up_poll_and_read ==="
llvm-objdump-19 -dr --disassemble-symbols=tnek_wake_up_poll_and_read "$A16_TNEK"

echo ""
echo "=== 4. A15 ccci_util_lib.ko collect_lk_boot_arguments around hdr_tbl_inf ==="
llvm-objdump-19 -dr --disassemble-symbols=collect_lk_boot_arguments "$A15_CCCI" | grep -B 5 -A 45 "0x2e\|#0xe\b\|#0x18\|#0x2d\|#0x10" | head -n 100
