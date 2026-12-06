import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

# 1. Print lines around 2.626573 in dmesg_v5_full.txt
lines = pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261205_192452_v5_612_rescueparty\dmesg_v5_full.txt").read_text(errors="replace").splitlines()
print("=== dmesg_v5_full.txt around ccci_util_lib init ===")
for i, l in enumerate(lines):
    if "ccci_util_broadcast_init" in l:
        for j in range(max(0, i-15), min(len(lines), i+15)):
            print(" ", lines[j][:180])
        break

sh = f"""#!/bin/bash
echo "=== libhfmanager.so ioctls ==="
llvm-objdump-19 -dr "{B}/analysis/libhfmanager.so" | grep -B 8 "bl.*<ioctl" | head -n 120

echo "=== A16 ccci_fsm_ioctl path to 0x24464 (0x4040432f) ==="
llvm-objdump-19 -d --start-address=0x23668 --stop-address=0x23700 "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
echo "--- branch tree around 0x23d6c..0x24470 ---"
llvm-objdump-19 -d --start-address=0x23d6c --stop-address=0x23e40 "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
echo "--- 0x23f50..0x23fb0 ---"
llvm-objdump-19 -d --start-address=0x23f50 --stop-address=0x23fb0 "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
echo "--- 0x24450..0x24478 ---"
llvm-objdump-19 -d --start-address=0x24450 --stop-address=0x24478 "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_hf_and_ccci.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_hf_and_ccci.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
