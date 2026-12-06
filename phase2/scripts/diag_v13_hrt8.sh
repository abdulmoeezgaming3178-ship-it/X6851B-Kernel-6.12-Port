#!/usr/bin/env bash
set -euo pipefail
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko
V1=/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/v1

echo "=== 1. Check vm_mmap in gki612/mm/util.c ==="
grep -n -A 25 "^unsigned long vm_mmap(" /root/gki612/mm/util.c || true

echo "=== 2. Check v1/mtk_layering_rule_base.c check_disp_info, set_disp_info, copy_layer_info_to_user ==="
python3 - <<'PY'
with open("/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/v1/mtk_layering_rule_base.c") as f:
    lines = f.readlines()
for kw in ["check_disp_info(", "_copy_layer_info_from_disp(", "set_disp_info(", "copy_layer_info_to_user(", "layering_rule_start(", "mtk_layering_rule_ioctl("]:
    for idx, l in enumerate(lines):
        if kw in l and (l.startswith("static ") or l.startswith("int ") or l.startswith("_copy_layer_info_from_disp")):
            print(f"--- {kw} at line {idx+1} ---")
            end = min(idx + (90 if "start" in kw else 60), len(lines))
            print("".join(f"{i+1:5d}: {lines[i]}" for i in range(idx, end)))
            break
PY

echo "=== 3. Check ALL strings in A16 mediatek_drm_v1.ko related to [HRT] or layering ==="
strings "$A16" | grep -E "\[HRT\]|layering_rule|check_disp_info|set_disp_info|copy_layer_info" | head -n 60

echo "=== 4. Check A16 mediatek_drm_v1.ko mtk_layering_rule_init ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_layering_rule_init "$A16" | head -n 90
