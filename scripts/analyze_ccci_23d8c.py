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
    if m: secs[m.group(1)] = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
sec = secs[".rodata.str1.1"]
def gs(off):
    e = sec.find(b"\\x00", off)
    return sec[off:e].decode("utf-8", errors="replace")

for label, s, e in [("0x23d84..0x23dc0", "0x23d84", "0x23dc0"), ("0x24570..0x245b8", "0x24570", "0x245b8")]:
    print(f"=== A16 ccci_fsm_ioctl {{label}} ===")
    dis = subprocess.check_output(["llvm-objdump-19", "-dr", f"--start-address={{s}}", f"--stop-address={{e}}", p], text=True)
    for l in dis.splitlines():
        m = re.search(r"\\.rodata\\.str1\\.1\\+0x([0-9a-f]+)", l)
        if m: print(f"{{l}}  /* {{gs(int(m.group(1),16))!r}} */")
        else: print(l)
PY
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_23d8c.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_23d8c.sh"], capture_output=True, text=True)
print(res.stdout)
