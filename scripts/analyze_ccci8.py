import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A15_CCCI="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

echo "=== A16 jump to 0x2523c (CCCI_IOC_SET_BOOT_DATA) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -B 30 -A 20 "2523c"

echo "=== A15 find exact string start for CCCI_IOC_SET_BOOT_DATA ==="
A15_OFF=$(python3 -c '
import subprocess, re
p = "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
data = open(p, "rb").read()
out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
for line in out.splitlines():
    m = re.search(r"(\\.rodata\\S*)\\s+PROGBITS\\s+[0-9a-f]+\\s+([0-9a-f]+)\\s+([0-9a-f]+)", line)
    if not m: continue
    sec = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
    pos = sec.find(b"CCCI_IOC_SET_BOOT_DATA")
    if pos != -1:
        st = sec.rfind(b"\\x00", 0, pos) + 1
        print(f"{{st:x}}")
')
echo "A15 str offset: $A15_OFF"
llvm-objdump-19 -dr --disassemble-symbols=fsm_md_data_ioctl "$A15_CCCI" | grep -B 30 -A 15 "+0x$A15_OFF"

echo "=== A15 check calls around ccci_md_set_boot_data (or jumps to 0x6eb3 handler) ==="
llvm-objdump-19 -d --disassemble-symbols=fsm_md_data_ioctl "$A15_CCCI" | grep -B 20 -A 10 "0x40.*43" | head -n 60
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci8.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci8.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
