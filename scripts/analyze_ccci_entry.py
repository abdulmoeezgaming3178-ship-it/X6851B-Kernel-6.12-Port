import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A16_U="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A16_M="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A15_M="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

echo "=== A16 ccci_util_lib .init.text around .bss+0x15d0 (0x900..0xa60) ==="
llvm-objdump-19 -dr -j .init.text --start-address=0x8e0 --stop-address=0xa60 "$A16_U"

echo "=== A16 port_dev_ioctl ==="
llvm-objdump-19 -dr --start-address=0x67d4 --stop-address=0x6950 "$A16_M"

echo "=== A16 dev_char_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=dev_char_ioctl "$A16_M"

echo "=== A15 dev_char_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=dev_char_ioctl "$A15_M"

echo "=== A16 ccci_fsm_ioctl entry (0x23668..0x23700) ==="
llvm-objdump-19 -dr --start-address=0x23668 --stop-address=0x236f0 "$A16_M"

echo "=== sensors.mediatek.V2.0.so ioctl strings & 0x4461xx constants ==="
llvm-objdump-19 -d "{B}/analysis/sensors.mediatek.V2.0.so" | grep -E "610[0-9a-f]|c044|4044|8044" | head -n 40
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_entry.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_entry.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
