import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A16_U="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A15_U="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== A16 ALL writes/refs to .bss+0x1534 ==="
llvm-objdump-19 -dr -j .init.text "$A16_U" | grep -B 6 -A 6 "1534"
llvm-objdump-19 -dr -j .text "$A16_U" | grep -B 4 -A 4 "1534" | head -n 45

echo "=== A16 ccci_md_all.ko check_rat_at_md_img / md_boot_data callers in A15 vs A16 ==="
echo "=== A15 check_rat_at_md_img ==="
llvm-objdump-19 -dr --disassemble-symbols=check_rat_at_md_img "$A15_U" | head -n 60
echo "=== A16 check_rat_at_md_img ==="
llvm-objdump-19 -dr --disassemble-symbols=check_rat_at_md_img "$A16_U" | head -n 60
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_1534.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_1534.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
