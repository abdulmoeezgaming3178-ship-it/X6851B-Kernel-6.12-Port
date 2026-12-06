#!/usr/bin/env bash
set -euo pipefail
HWC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/hwcomposer.mtk_common.so

echo "=== 1. Check ALL DRM ioctl constants (0x....64..) in hwcomposer.mtk_common.so ==="
python3 - <<'PY'
import subprocess, re

HWC = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/hwcomposer.mtk_common.so"
# Disassemble all .text and look for ioctl calls or movk ... #0x64..
out = subprocess.check_output(["llvm-objdump-19", "-d", HWC], text=True)
lines = out.splitlines()
cur_fn = ""
hits = []
for i, l in enumerate(lines):
    if l.endswith(">:"):
        cur_fn = l
    if "<ioctl@plt>" in l or "<drmIoctl@plt>" in l:
        ctx = "\n".join(lines[max(0, i-10):i+2])
        hits.append((cur_fn, ctx))
print(f"Found {len(hits)} ioctl/drmIoctl call sites:")
for fn, ctx in hits:
    print(f"\n--- {fn} ---")
    print(ctx)
PY

echo "=== 2. Check ALL DRM property name strings in hwcomposer.mtk_common.so ==="
strings "$HWC" | grep -E "^(PLANE_PROP_|CRTC_PROP_|CONNECTOR_PROP_|SKIP_CONFIG|PRESENT_FENCE|SF_PRESENT_FENCE|OUTPUT_SCENARIO|LYE_BLOB|HRT_|MML_|MSYNC|CWB|DOZE|DIM|ALPHA|BLEND|FB_ID|CRTC_ID|SRC_|DST_|ZPOS|COLOR_|ROTATION|IN_FENCE|OUT_FENCE|ACTIVE|MODE_ID|VRR|DATASPACE|COMPRESS|SECURE|FBDC)" | sort -u

echo "=== 3. Check DrmHrt::fillLayerConfigList & fillLayerInfoOfDispatcherJob offsets ==="
llvm-objdump-19 -d --start-address=0xfb67c --stop-address=0xfb7f0 "$HWC"
echo "--- DrmHrt::fillLayerInfoOfDispatcherJob first 80 insns ---"
llvm-objdump-19 -d --start-address=0xfc0e0 --stop-address=0xfc220 "$HWC"
