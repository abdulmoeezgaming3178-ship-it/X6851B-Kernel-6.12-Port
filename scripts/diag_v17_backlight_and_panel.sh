#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Active panel modules in A15 vs A16 ==="
ls "$BASE/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/" 2>/dev/null | grep -iE 'panel|led|lcm|drm' || true
echo "--- A16 vendor_boot panel/led modules ---"
ls "$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/" 2>/dev/null | grep -iE 'panel|led|lcm|drm' || true
echo "--- A16 vendor_dlkm panel/led modules ---"
ls "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/" 2>/dev/null | grep -iE 'panel|led|lcm|drm' || true

echo "=== 2. Check panel DTS in A15 vs A16 ==="
python3 - <<'PY'
import re
for label, p in [
    ("A15 dtbo", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/dts_stock_a15/dtbo_0.dts"),
    ("A16 dtbo", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/dts_stock_a16/dtbo_0.dts"),
]:
    s = open(p, errors="ignore").read()
    print(f"--- {label} panel compatibles ---")
    for m in re.finditer(r'panel[0-9a-zA-Z_-]*\s*\{[^}]*compatible\s*=\s*"([^"]+)"', s, re.S):
        print(" ", m.group(0).splitlines()[0].strip(), "->", m.group(1))
PY

echo "=== 3. Check leds-mtk.ko & leds-mtk-disp.ko strings ==="
strings "$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/leds-mtk.ko" | grep -iE 'max-brightness|max-hw-brightness|led-bits|doze|limit|scale|map|brightness' | head -n 40
echo "--- leds-mtk-disp.ko ---"
strings "$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/leds-mtk-disp.ko" | grep -iE 'max-brightness|max-hw-brightness|led-bits|doze|limit|scale|map|brightness' | head -n 40
