import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A16_HF="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A15_HF="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"

echo "=== A15 hf_manager_write cmp ==="
llvm-objdump-19 -d --disassemble-symbols=hf_manager_write "$A15_HF" | head -n 30

echo "=== A16 hf_manager_ioctl ALL ioctl constants ==="
llvm-objdump-19 -d --start-address=0x2fe0 --stop-address=0x4160 "$A16_HF" | grep -B 1 -A 4 -E "mov.*#0x61[0-9a-f][0-9a-f]|mov.*#0x63[0-9a-f][0-9a-f]"

echo "=== A16 hf_manager_ioctl full switch & copy sizes ==="
python3 - << 'PY'
import subprocess, re
dis = subprocess.check_output(["llvm-objdump-19", "-dr", "--start-address=0x2fe0", "--stop-address=0x4160", "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"], text=True).splitlines()
for i, l in enumerate(dis):
    if any(k in l for k in ["_inline_copy_from_user", "0x610", "0x630", "0x40", "0x80", "0xc0", "copy_to_user", "sttr"]):
        if any(k in l for k in ["_inline_copy_from_user", "0x610", "0x630", "lsl #16"]):
            print(f"L{{i}}: {{l}}")
            if "_inline_copy_from_user" in l:
                for k in range(max(0,i-4), i):
                    print(f"      {{dis[k]}}")
PY

echo "=== A16 hf_manager_fops & device registration ==="
llvm-objdump-19 -dr --disassemble-symbols=hf_manager_init "$A16_HF" | head -n 80
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_hf_ioctls.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_hf_ioctls.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
