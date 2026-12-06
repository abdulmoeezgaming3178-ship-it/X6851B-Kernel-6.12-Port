#!/bin/bash

echo "=== 1. Check unpacked stock_a15 & stock_a16 layout ==="
find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked -maxdepth 3 2>/dev/null | head -n 40
find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16 -maxdepth 3 2>/dev/null | head -n 40

echo ""
echo "=== 2. Check A15 vs A16 vcodec modules ==="
find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16 -name '*vcodec*.ko' -o -name '*vcu*.ko' -o -name '*vcp*.ko' 2>/dev/null | sort

echo ""
echo "=== 3. Check SCP @1c700000 in A15 vs v17 DTBs ==="
A15_DTB=$(find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked -name 'dtb' | head -n 1)
V17_DTB=$(find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17 -name '*dtb*' -type f | head -n 1)
echo "A15_DTB=$A15_DTB"
echo "V17_DTB=$V17_DTB"
python3 - "$A15_DTB" "$V17_DTB" <<'EOF'
import sys, subprocess, re
def dump_node(dtb, name):
    dts = subprocess.check_output(['dtc', '-I', 'dtb', '-O', 'dts', dtb], stderr=subprocess.DEVNULL).decode('utf-8', 'replace')
    idx = dts.find(name)
    if idx < 0: return 'NOT FOUND'
    # find balanced braces
    start = dts.find('{', idx)
    depth = 0
    for i in range(start, len(dts)):
        if dts[i] == '{': depth += 1
        elif dts[i] == '}':
            depth -= 1
            if depth == 0:
                return dts[idx:i+2]
    return dts[idx:idx+2000]

print("--- A15 scp@1c700000 ---")
print(dump_node(sys.argv[1], 'scp@1c700000'))
print("--- v17 scp@1c700000 ---")
print(dump_node(sys.argv[2], 'scp@1c700000'))
EOF

echo ""
echo "=== 4. Disassemble who sends IPI 29 (0x1d) in stock_a16 scp-related .ko ==="
A16_MOD=$(dirname $(find /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16 -name 'scp.ko' | head -n 1))
echo "A16_MOD=$A16_MOD"
for m in scp.ko ccci_fsm_scp.ko mtk-vow.ko sensorhub.ko snd-soc-mtk-scp-ultra.ko ts_scp_common.ko; do
    if [ -f "$A16_MOD/$m" ]; then
        hits=$(llvm-objdump -dr "$A16_MOD/$m" | grep -B 8 -A 2 'mtk_ipi_send\|mtk_ipi_register' | grep -E '0x1d|w1, #0x1d|x1, #0x1d' || true)
        if [ -n "$hits" ]; then
            echo "*** HIT 0x1d in $m ***"
            llvm-objdump -dr "$A16_MOD/$m" | grep -B 10 -A 2 'mtk_ipi_send\|mtk_ipi_register' | grep -C 6 '0x1d' | head -n 40
        fi
    fi
done

echo ""
echo "=== 5. Check A16 mtk-vcodec BUILD.bazel and vdec/venc ipi_msg.h vs A15 ==="
cat /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/BUILD.bazel | head -n 100
echo "--- diff A15 vs A16 vdec_ipi_msg.h (enums) ---"
grep -n 'AP_IPIMSG_DEC_' /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/vdec_ipi_msg.h
echo "--- A16 vdec_ipi_msg.h ---"
grep -n 'AP_IPIMSG_DEC_' /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/vdec_ipi_msg.h
echo "--- A15 venc_ipi_msg.h ---"
grep -n 'AP_IPIMSG_ENC_' /root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec/venc_ipi_msg.h
echo "--- A16 venc_ipi_msg.h ---"
grep -n 'AP_IPIMSG_ENC_' /root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec/venc_ipi_msg.h
