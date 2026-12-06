#!/bin/bash
set -e
echo "=== 1. Check ramabondanp/alps-kernel_device_modules commits on mediatek_drm ==="
curl -s "https://api.github.com/repos/ramabondanp/alps-kernel_device_modules/commits?sha=x6871-android16-6.12&path=drivers/gpu/drm/mediatek&per_page=30" | python3 -c "
import sys, json
d = json.load(sys.stdin)
if isinstance(d, list):
    for c in d:
        print(c['sha'][:10], c['commit']['message'].splitlines()[0])
else:
    print(d)
"
echo "=== 2. Check ramabondanp commits on include/uapi/drm/mediatek_drm.h ==="
curl -s "https://api.github.com/repos/ramabondanp/alps-kernel_device_modules/commits?sha=x6871-android16-6.12&path=include/uapi/drm/mediatek_drm.h&per_page=20" | python3 -c "
import sys, json
d = json.load(sys.stdin)
if isinstance(d, list):
    for c in d:
        print(c['sha'][:10], c['commit']['message'].splitlines()[0])
else:
    print(d)
"
echo "=== 3. Check A15 mediatek-drm.ko mtk_crtc_property & mtk_plane_property ==="
python3 - << 'EOF'
import struct
A15 = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
data = open(A15, 'rb').read()
# Find strings near OVERLAP_LAYER_NUM and NEXT_BUFF_IDX
for anchor in [b"OVERLAP_LAYER_NUM\x00", b"SKIP_CONFIG\x00", b"PLANE_ALPHA\x00", b"ALPHA_CON\x00", b"NEXT_BUFF_IDX\x00"]:
    idx = data.find(anchor)
    print(f"A15 {anchor[:-1].decode()}: {hex(idx) if idx>=0 else 'MISSING'}")
EOF
