import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A15_CCCI="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

echo "=== A15 ALL bl to ccci_md_set_boot_data ==="
llvm-objdump-19 -dr "$A15_CCCI" | grep -B 35 -A 15 "bl.*<ccci_md_set_boot_data>"
echo "=== A16 ALL bl to ccci_md_set_boot_data ==="
llvm-objdump-19 -dr "$A16_CCCI" | grep -B 35 -A 15 "bl.*<ccci_md_set_boot_data>"

echo "=== A15 ioctl functions ==="
llvm-nm-19 "$A15_CCCI" | grep -i ioctl
echo "=== A16 ioctl functions ==="
llvm-nm-19 "$A16_CCCI" | grep -i ioctl
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci5.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci5.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
