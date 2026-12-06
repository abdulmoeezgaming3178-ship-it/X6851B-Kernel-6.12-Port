import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
echo "=== libhfmanager.so ALL symbols ==="
llvm-nm-19 -D "{B}/analysis/libhfmanager.so" | grep -i "HfManager"
echo "=== libhfmanager.so ALL ioctl commands ==="
llvm-objdump-19 -d "{B}/analysis/libhfmanager.so" | grep -E "610[0-9a-f]|630[0-9a-f]|c044|4044|8044|bl.*<ioctl|bl.*<read|bl.*<write" | head -n 90
echo "=== A16 hf_manager.ko read/write sizes & ioctl cmds ==="
llvm-objdump-19 -d --disassemble-symbols=hf_manager_read "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
llvm-objdump-19 -d --disassemble-symbols=hf_manager_write "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
echo "=== A15 hf_manager.ko read/write sizes ==="
llvm-objdump-19 -d --disassemble-symbols=hf_manager_read "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
llvm-objdump-19 -d --disassemble-symbols=hf_manager_write "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko" | head -n 55
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_hf_full.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_hf_full.sh"], capture_output=True, text=True)
out = pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\analysis\hf_abi_diff.txt")
out.write_text(res.stdout, encoding="utf-8")
print(res.stdout[:13000])
