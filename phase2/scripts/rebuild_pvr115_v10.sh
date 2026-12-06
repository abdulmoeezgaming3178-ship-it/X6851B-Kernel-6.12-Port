#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"
RTM="/root/build_pvr_115/pvr"
OUT_WIN="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out"

cd "$RTM"
python3 - << 'PYEOF'
p = 'services/server/env/linux/pvr_drm.c'
s = open(p).read()
if 'FOP_UNSIGNED_OFFSET' not in s:
    old = '\t.read\t\t\t= drm_read,\n'
    assert old in s, 'drm_read anchor not found in pvr_drm.c'
    s = s.replace(old, old + '\t.fop_flags\t\t= FOP_UNSIGNED_OFFSET,\n', 1)
    open(p, 'w').write(s)
    print('Added .fop_flags = FOP_UNSIGNED_OFFSET to pvr_drm_fops')
else:
    print('FOP_UNSIGNED_OFFSET already present')
PYEOF

make -C /root/gki612 M="$RTM" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules
cp "$RTM/pvrsrvkm.ko" "$OUT_WIN/pvrsrvkm.debug.ko"
llvm-strip --strip-debug -o "$OUT_WIN/pvrsrvkm.ko" "$RTM/pvrsrvkm.ko"
ls -lh "$OUT_WIN/pvrsrvkm.ko"
echo "=== UBSAN brk count ==="
llvm-objdump-19 -d "$OUT_WIN/pvrsrvkm.ko" | grep -c 'brk.*#0x55' || true
