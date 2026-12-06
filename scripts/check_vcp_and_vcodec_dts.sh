#!/bin/bash

echo "=== 1. Check VCP exported symbols in Module.symvers.stock612 ==="
grep -E '\b(vcp_|is_vcp|get_vcp|trigger_vcp|feature_table)' /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612 | awk '{print $2, $3}' | sort -u

echo ""
echo "=== 2. Check A16 vcp_status.h & vcp_ipi_pin.h ==="
cat /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp/include/vcp_status.h
echo "--- vcp_ipi_pin.h ---"
cat /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp/include/vcp_ipi_pin.h 2>/dev/null || find /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp -name '*.h'

echo ""
echo "=== 3. Check A15 vs A16 vcp_reg.h / VDEC_FEATURE_ID / VENC_FEATURE_ID / IPI_OUT_VDEC_1 ==="
find /root/vcodec_src/a15_vcodec/drivers/misc/mediatek/vcp /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp -name '*.h' 2>/dev/null
grep -rn 'VDEC_FEATURE_ID\|VENC_FEATURE_ID\|IPI_OUT_VDEC_1\|IPI_IN_VDEC_1\|IPI_OUT_VENC_0\|IPI_IN_VENC_0\|VDEC_MEM_ID\|VENC_MEM_ID' /root/vcodec_src/a15_vcodec/drivers/misc/mediatek/vcp /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp 2>/dev/null

echo ""
echo "=== 4. Check A16 vdec/venc DTB nodes in dtb_v17.dts ==="
python3 - <<'EOF'
dts = open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/dtb_v17.dts').read()
for pat in ['mt6855-vcodec-dec', 'mt6855-vcodec-enc', 'mediatek,vdec_gcon', 'mediatek,venc_gcon']:
    idx = dts.find(pat)
    if idx < 0:
        print(f"NOT FOUND: {pat}")
        continue
    start = dts.rfind('\n', 0, idx - 60)
    # walk back to node header
    brace = dts.rfind('{', 0, idx)
    nl = dts.rfind('\n', 0, brace)
    d = 0
    for j in range(brace, len(dts)):
        if dts[j] == '{': d += 1
        elif dts[j] == '}':
            d -= 1
            if d == 0:
                print(f"--- node with {pat} ---")
                print(dts[nl+1:j+2])
                break
EOF
