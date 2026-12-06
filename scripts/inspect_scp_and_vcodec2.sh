#!/bin/bash
set -e

echo "=== 1. Check builds/phase1_stock612_v17/_work DTBs & scripts/build_phase1_v17.py ==="
ls -la /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/ 2>/dev/null || true
grep -n -C 5 "scp@1c700000" /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/scripts/build_phase1_v*.py 2>/dev/null | head -n 60

echo ""
echo "=== 2. Extract scp@1c700000 from A15 vs v17 DTS ==="
python3 - <<'EOF'
import subprocess, os
def split_dtbs(path):
    data = open(path, 'rb').read()
    off = 0
    out = []
    while True:
        idx = data.find(b'\xd0\x0d\xfe\xed', off)
        if idx < 0: break
        sz = int.from_bytes(data[idx+4:idx+8], 'big')
        if sz < 64 or idx + sz > len(data):
            off = idx + 4
            continue
        out.append(data[idx:idx+sz])
        off = idx + sz
    return out

def dump_scp(path, label):
    dtbs = split_dtbs(path)
    print(f"=== {label}: {len(dtbs)} dtb(s) ===")
    for i, blob in enumerate(dtbs):
        tmp = f"/tmp/tmp_{label}_{i}.dtb"
        open(tmp, 'wb').write(blob)
        dts = subprocess.check_output(['dtc', '-I', 'dtb', '-O', 'dts', tmp], stderr=subprocess.DEVNULL).decode('utf-8', 'replace')
        idx = dts.find('scp@1c700000')
        if idx >= 0:
            s = dts.find('{', idx)
            d = 0
            for j in range(s, len(dts)):
                if dts[j] == '{': d += 1
                elif dts[j] == '}':
                    d -= 1
                    if d == 0:
                        print(f"[dtb #{i}]")
                        print(dts[idx:j+2])
                        break
        else:
            print(f"[dtb #{i}] no scp@1c700000")

dump_scp('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/dtb', 'a15')
v17_dtb = '/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/dtb_v17'
if not os.path.exists(v17_dtb):
    # find any dtb in _work
    for fn in os.listdir('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work'):
        if 'dtb' in fn and not fn.endswith('.dts') and not fn.endswith('.img'):
            v17_dtb = os.path.join('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work', fn)
            break
if os.path.exists(v17_dtb):
    dump_scp(v17_dtb, 'v17')
EOF

echo ""
echo "=== 3. Check stock_a15 mtk-vcodec-dec-v1.ko & enc-v1.ko imports vs phase2/Module.symvers.stock612 ==="
A15_DEC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec-v1.ko
A15_ENC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc-v1.ko
SYMVERS=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612

echo "--- modinfo A15 dec-v1 ---"
modinfo "$A15_DEC" | grep -E 'filename|alias|depends'
echo "--- modinfo A15 enc-v1 ---"
modinfo "$A15_ENC" | grep -E 'filename|alias|depends'

echo "--- vcp / vcu / vcodec / slbc / mtk_icc / cmdq / smi symbols in Module.symvers.stock612 ---"
grep -E '\b(vcp_|mtk_vcodec_|vcu_|slbc_|mtk_icc_|cmdq_|mtk_smi_|mtk_mmdvfs_|mmdvfs_|mtk_iommu|dma_heap|mtk_v4l2)' "$SYMVERS" | awk '{print $2, $3}' | sort -u | head -n 120
