#!/bin/bash

echo "=== 1. Compare A15 vs v17 vdec, venc, and vcp@1ec00000 DTB nodes ==="
python3 - <<'EOF'
import subprocess, re
a15_raw = open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/dtb', 'rb').read()
idx = a15_raw.find(b'\xd0\x0d\xfe\xed')
sz = int.from_bytes(a15_raw[idx+4:idx+8], 'big')
open('/tmp/a15_base.dtb', 'wb').write(a15_raw[idx:idx+sz])
a15_dts = subprocess.check_output(['dtc', '-I', 'dtb', '-O', 'dts', '/tmp/a15_base.dtb'], stderr=subprocess.DEVNULL).decode('utf-8', 'replace')
v17_dts = open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/merged_v17.dts').read()

def dump_matching(dts, label, patterns):
    print(f"================ {label} ================")
    for pat in patterns:
        for m in re.finditer(pat, dts):
            s = dts.find('{', m.start())
            if s < 0: continue
            d = 0
            for j in range(s, len(dts)):
                if dts[j] == '{': d += 1
                elif dts[j] == '}':
                    d -= 1
                    if d == 0:
                        print(dts[m.start():j+2])
                        break

dump_matching(a15_dts, 'A15', [r'vcp@1ec00000\s*\{', r'vcodec_dec[^\n\{]*\{', r'vcodec_enc[^\n\{]*\{', r'vdec@16000000\s*\{', r'venc@170[02]0000\s*\{'])
dump_matching(v17_dts, 'V17', [r'vcp@1ec00000\s*\{'])
EOF
