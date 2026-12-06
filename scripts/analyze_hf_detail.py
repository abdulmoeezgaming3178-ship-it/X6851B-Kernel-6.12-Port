import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A16_HF="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A15_HF="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"

echo "=== A16 hf_manager init_module ==="
llvm-objdump-19 -dr --disassemble-symbols=init_module "$A16_HF" | head -n 90

echo "=== A16 0xc0086101 handler (0x35dc..0x3660) ==="
llvm-objdump-19 -dr --start-address=0x35dc --stop-address=0x3660 "$A16_HF"

echo "=== A16 0xc0446106 handler (find jump from 31c8) ==="
llvm-objdump-19 -dr --start-address=0x31c0 --stop-address=0x326c "$A16_HF"
llvm-objdump-19 -dr --start-address=0x3438 --stop-address=0x347c "$A16_HF"
llvm-objdump-19 -dr --start-address=0x3a00 --stop-address=0x3aa0 "$A16_HF"
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_hf_detail.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_hf_detail.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
