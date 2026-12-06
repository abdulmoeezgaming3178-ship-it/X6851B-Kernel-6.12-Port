#!/bin/bash

echo "=== 1. Check vcp@1ec00000 and scp@1c700000 in dtb_v17.dts ==="
python3 - <<'EOF'
dts = open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/dtb_v17.dts').read()
for name in ['scp@1c700000', 'vcp@1ec00000']:
    idx = dts.find(name)
    s = dts.find('{', idx)
    d = 0
    for j in range(s, len(dts)):
        if dts[j] == '{': d += 1
        elif dts[j] == '}':
            d -= 1
            if d == 0:
                print(f"--- {name} ---")
                print(dts[idx:j+2])
                break
EOF

echo ""
echo "=== 2. Check ALL non-kernel undefined symbols of stock_a15 mtk-vcodec-dec-v1.ko & enc-v1.ko vs stock612 symvers ==="
python3 - <<'EOF'
import subprocess
symvers = {}
for line in open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612'):
    parts = line.strip().split()
    if len(parts) >= 3:
        symvers[parts[1]] = parts[2]

for name, path in [
    ('dec-v1', '/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec-v1.ko'),
    ('enc-v1', '/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc-v1.ko'),
]:
    out = subprocess.check_output(['llvm-nm', '-u', path]).decode()
    syms = [l.split()[-1] for l in out.splitlines() if l.strip()]
    missing = [s for s in syms if s not in symvers]
    mtk_present = [(s, symvers[s]) for s in syms if s in symvers and symvers[s] != 'vmlinux']
    print(f"=== {name}: {len(syms)} imports, {len(missing)} NOT in stock612 symvers ===")
    print("  MISSING:")
    for s in sorted(missing):
        print(f"    - {s}")
    print("  NON-VMLINUX PRESENT IN STOCK612:")
    for s, mod in sorted(mtk_present, key=lambda x: (x[1], x[0])):
        print(f"    + {s} ({mod})")
EOF
