#!/usr/bin/env bash
set -euo pipefail
A15=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko
A16=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko

echo "=== 1. v1/mtk_layering_rule_base.c _copy_layer_info_by_disp & mtk_layering_rule_ioctl ==="
python3 - <<'PY'
with open("/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/v1/mtk_layering_rule_base.c") as f:
    lines = f.readlines()
for kw in ["_copy_layer_info_by_disp(", "mtk_layering_rule_ioctl(", "static int calc_hrt_num("]:
    for idx, l in enumerate(lines):
        if kw in l:
            print(f"--- {kw} at line {idx+1} ---")
            end = min(idx + 55, len(lines))
            print("".join(f"{i+1:5d}: {lines[i]}" for i in range(idx, end)))
            break
PY

echo "=== 2. Check A16 mtk_drm_get_info_ioctl vs A15 ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_get_info_ioctl "$A15" | head -n 50 || true
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_get_info_ioctl "$A16" | head -n 65 || true

echo "=== 3. Check ALL strings in A16 mediatek_drm_v1.ko around hrt_num / calc_hrt_num ==="
strings "$A16" | grep -i -E "hrt_num|calc_hrt|layering_rule_ioctl|gles invalid|invalid mode|invalid layer|copy failed" | head -n 50

echo "=== 4. Check A16 mtk_drm_layering_rule_ioctl_compat? ==="
llvm-nm-19 "$A16" | grep -E "layering_rule|hrt_num|disp_info|disp_caps" | head -n 40
