import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A15_U="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A16_U="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== A15 set_soc_md_rt_rat_str / set_soc_md_rt_rat_by_idx / check_rat_at_md_img ==="
llvm-objdump-19 -dr --disassemble-symbols=set_soc_md_rt_rat_str "$A15_U" | head -n 90
echo "=== A16 set_soc_md_rt_rat_str ==="
llvm-objdump-19 -dr --disassemble-symbols=set_soc_md_rt_rat_str "$A16_U" | head -n 90
echo "=== A16 set_soc_md_rt_rat_by_idx ==="
llvm-objdump-19 -dr --disassemble-symbols=set_soc_md_rt_rat_by_idx "$A16_U" | head -n 70
echo "=== A16 ccci_util_lib rat / md_boot / chosen / atag strings ==="
strings "$A16_U" | grep -i -E "rat|atag|chosen|md_boot|legacy|default_rat|md_img" | sort -u | head -n 45
echo "=== A15 ccci_util_lib rat / md_boot / chosen / atag strings ==="
strings "$A15_U" | grep -i -E "rat|atag|chosen|md_boot|legacy|default_rat|md_img" | sort -u | head -n 45
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_util.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_util.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
