import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
python3 - << 'PY'
import subprocess, re
p = "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
data = open(p, "rb").read()
out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
secs = {{}}
for line in out.splitlines():
    m = re.search(r"(\\.rodata\\S*)\\s+PROGBITS\\s+[0-9a-f]+\\s+([0-9a-f]+)\\s+([0-9a-f]+)", line)
    if m:
        secs[m.group(1)] = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
sec = secs[".rodata.str1.1"]
for off in [0x11ec9, 0x169cc, 0xe996, 0x15f41, 0x735e, 0x18e53, 0x1145c, 0xf8f6, 0x12c93, 0xa7b7, 0x5a84, 0x175ee, 0x11fa7, 0xa7e4]:
    end = sec.find(b"\\x00", off)
    print(f"0x{{off:x}}: {{sec[off:end].decode('utf-8', errors='replace')!r}}")
PY

echo "=== A16 ccci_fsm_ioctl 0x24464..0x244dc ==="
llvm-objdump-19 -dr --start-address=0x24464 --stop-address=0x244dc "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

echo "=== A16 ccci_md_all.ko boot_data / atag / rat symbols ==="
llvm-nm-19 "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko" | grep -i -E "rat|boot|atag|mddriver|ccci_md_register"
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci11.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci11.sh"], capture_output=True, text=True)
print(res.stdout[:12000])
