import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
python3 - << 'PY'
import subprocess, re
for tag, p in [("A15", "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"),
               ("A16", "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko")]:
    data = open(p, "rb").read()
    out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
    for line in out.splitlines():
        m = re.search(r"(\\.rodata\\S*)\\s+PROGBITS\\s+[0-9a-f]+\\s+([0-9a-f]+)\\s+([0-9a-f]+)", line)
        if not m: continue
        name, off, sz = m.group(1), int(m.group(2), 16), int(m.group(3), 16)
        sec = data[off:off+sz]
        for s in [b"CCCI_IOC_SET_BOOT_DATA", b"ccci_set_md_boot_data"]:
            pos = sec.find(s)
            if pos != -1:
                print(f"{{tag}} {{name}}+0x{{pos:x}} : {{s.decode()}}")
PY

echo "=== A15 fsm_md_data_ioctl ref to 0x6eb7 / 0x4cf7 ==="
llvm-objdump-19 -dr --disassemble-symbols=fsm_md_data_ioctl "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko" | grep -B 20 -A 20 "6eb7\\|4cf7" | head -n 90

echo "=== A16 ccci_fsm_ioctl ref to SET_BOOT_DATA ==="
A16_OFF=$(python3 -c '
import subprocess, re
p = "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
data = open(p, "rb").read()
out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
for line in out.splitlines():
    m = re.search(r"(\\.rodata\\S*)\\s+PROGBITS\\s+[0-9a-f]+\\s+([0-9a-f]+)\\s+([0-9a-f]+)", line)
    if not m: continue
    sec = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
    pos = sec.find(b"CCCI_IOC_SET_BOOT_DATA")
    if pos != -1:
        # back up to string start (preceding null)
        st = sec.rfind(b"\\x00", 0, pos) + 1
        print(f"{{st:x}}")
')
echo "A16 str offset: $A16_OFF"
llvm-objdump-19 -dr "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko" | grep -B 35 -A 25 "+0x$A16_OFF" | head -n 100
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci7.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci7.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
