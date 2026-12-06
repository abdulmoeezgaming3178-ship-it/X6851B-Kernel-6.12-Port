#!/bin/bash

echo "=== 1. Find vcodec/vdec/venc nodes in merged_v17.dts ==="
grep -n -E 'vcodec|vdec|venc' /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/merged_v17.dts | grep -E 'compatible|@|\{' | head -n 50

echo ""
echo "=== 2. Dump full vcodec_dec and vcodec_enc nodes in merged_v17.dts & A15 dtb ==="
python3 - <<'EOF'
import re
dts = open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/merged_v17.dts').read()
for m in re.finditer(r'([a-zA-Z0-9_,-]*(?:vcodec|vdec|venc)[a-zA-Z0-9_@,-]*)\s*\{', dts):
    name = m.group(1)
    if 'clk' in name or 'larb' in name or 'iommu' in name or 'power' in name or 'pd' in name:
        continue
    s = m.end() - 1
    d = 0
    for j in range(s, len(dts)):
        if dts[j] == '{': d += 1
        elif dts[j] == '}':
            d -= 1
            if d == 0:
                body = dts[m.start():j+2]
                if 'compatible' in body and len(body) < 6000:
                    print(f"=== {name} ===")
                    print(body)
                break
EOF

echo ""
echo "=== 3. Check A16 vcp/include/vcp.h & vcp/rv/vcp_status.h ==="
cat /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp/include/vcp.h
echo "--- vcp/rv/vcp_status.h ---"
cat /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/vcp/rv/vcp_status.h
