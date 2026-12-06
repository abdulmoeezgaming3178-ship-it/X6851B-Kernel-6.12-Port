#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A15_VDEC="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec-v1.ko"
A16_VDEC="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec.ko"
A15_VENC="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc-v1.ko"
A16_VENC="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc.ko"

echo "=== 1. A15 vs A16 vdec_vcp_get_param ==="
echo "--- A15 vdec_vcp_get_param ---"
llvm-objdump-19 -dr --disassemble-symbols=vdec_vcp_get_param "$A15_VDEC" | head -n 95
echo "--- A16 vdec_vcp_get_param ---"
llvm-objdump-19 -dr --disassemble-symbols=vdec_vcp_get_param "$A16_VDEC" | head -n 95

echo ""
echo "=== 2. Check ALL msg_id constants (0xa000..0xa200) in A15 vs A16 vdec ==="
echo "--- A15 vdec 0xa... ---"
llvm-objdump-19 -d "$A15_VDEC" | grep -E "#0xa[0123][0-9a-f]{2}\b" | head -n 40
echo "--- A16 vdec 0xa... ---"
llvm-objdump-19 -d "$A16_VDEC" | grep -E "#0xa[0123][0-9a-f]{2}\b" | head -n 40

echo ""
echo "=== 3. Check A16 vdec_vcp_ipi_send (how msg/len is sent!) ==="
llvm-objdump-19 -dr --disassemble-symbols=vdec_vcp_ipi_send "$A16_VDEC" | grep -E "vdec_vcp_ipi_send|mtk_ipi_send|mov\s+w[12345],|str|ldr|add\s+x3|cmp|0x12|0x48|0x58" | head -n 70
echo "--- A15 vdec_vcp_ipi_send ---"
llvm-objdump-19 -dr --disassemble-symbols=vdec_vcp_ipi_send "$A15_VDEC" | grep -E "vdec_vcp_ipi_send|mtk_ipi_send|mov\s+w[12345],|str|ldr|add\s+x3|cmp|0x12|0x48|0x58" | head -n 70
