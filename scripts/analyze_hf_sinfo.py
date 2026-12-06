import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
echo "=== libhfmanager.so getSensorInfo (0x4688..0x47e8) ==="
llvm-objdump-19 -dr --start-address=0x4688 --stop-address=0x47e8 "{B}/analysis/libhfmanager.so"

echo "=== A16 hf_manager.ko .init.text cdev/misc registration ==="
llvm-objdump-19 -dr -j .init.text "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | grep -B 4 -A 2 "CALL26.*cdev\\|CALL26.*misc\\|CALL26.*device_create\\|hf_manager_fops"
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_hf_sinfo.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_hf_sinfo.sh"], capture_output=True, text=True)
print(res.stdout[:12000])
