import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A15_U="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A16_U="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== A15 ccci_util_lib atag / chosen / mdinfo strings ==="
strings "$A15_U" | grep -i -E "atag|mdinfo|md_info|md-info|md_type|mddriver|md-gen|md_gen|smem|header|tag|lk_" | sort -u | head -n 50
echo "=== A16 ccci_util_lib atag / chosen / mdinfo strings ==="
strings "$A16_U" | grep -i -E "atag|mdinfo|md_info|md-info|md_type|mddriver|md-gen|md_gen|smem|header|tag|lk_" | sort -u | head -n 50

echo "=== A16 get_md_img_type ==="
llvm-objdump-19 -dr --disassemble-symbols=get_md_img_type "$A16_U"

echo "=== A15 vs A16 ccci_util_lib init funcs ==="
llvm-nm-19 "$A16_U" | grep -i -E "init|parse|tag|mdinfo|hdr|img_type|rat" | head -n 50
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_atag.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_atag.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
