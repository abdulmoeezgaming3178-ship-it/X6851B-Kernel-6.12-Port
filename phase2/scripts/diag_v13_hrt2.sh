#!/usr/bin/env bash
set -euo pipefail
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko
A15=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/lib/modules/mediatek-drm.ko
SRC=/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/mtk_layering_rule_base.c

echo "=== 1. check_disp_info & set_disp_info in mtk_layering_rule_base.c ==="
grep -n -E "^static .* (check_disp_info|set_disp_info|mtk_layering_rule_ioctl)\(" "$SRC" || true
python3 - <<'PY'
with open("/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/mtk_layering_rule_base.c") as f:
    lines = f.readlines()
for kw in ["check_disp_info(", "set_disp_info(", "mtk_layering_rule_ioctl("]:
    for idx, l in enumerate(lines):
        if l.startswith("static ") and kw in l or (l.startswith("int ") and kw in l):
            print(f"--- {kw} at line {idx+1} ---")
            print("".join(f"{i+1:5d}: {lines[i]}" for i in range(idx, min(idx+120, len(lines)))))
            break
PY

echo "=== 2. A16 layering_rule_start failure paths 0x14f310-0x14fa80 ==="
llvm-objdump-19 -dr --start-address=0x14f310 --stop-address=0x14fa80 "$A16"

echo "=== 3. A16 mtk_layering_rule_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_layering_rule_ioctl "$A16"

echo "=== 4. A15 mtk_layering_rule_ioctl & check_disp_info ==="
llvm-nm-19 "$A15" | grep -E "layering_rule|disp_info" | head -n 40
llvm-objdump-19 -dr --disassemble-symbols=mtk_layering_rule_ioctl "$A15" || true
