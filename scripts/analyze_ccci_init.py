import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
python3 - << 'PY'
import subprocess, re
p = "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
data = open(p, "rb").read()
out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
secs = {{}}
for line in out.splitlines():
    m = re.search(r"(\\.rodata\\S*)\\s+PROGBITS\\s+[0-9a-f]+\\s+([0-9a-f]+)\\s+([0-9a-f]+)", line)
    if m:
        secs[m.group(1)] = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
sec = secs[".rodata.str1.1"]
def get_str(off):
    end = sec.find(b"\\x00", off)
    return sec[off:end].decode("utf-8", errors="replace")

dis = subprocess.check_output(["llvm-objdump-19", "-dr", "-j", ".init.text", p], text=True)
# annotate .rodata.str1.1+0x... references inline!
for line in dis.splitlines():
    m = re.search(r"\\.rodata\\.str1\\.1\\+0x([0-9a-f]+)", line)
    if m:
        s = get_str(int(m.group(1), 16))
        print(f"{{line}}   /* {{s!r}} */")
    elif any(k in line for k in ["<ccci_util_fo_init>", "<collect_lk_boot_arguments>", "CALL26", "b.", "cbz", "cbnz", "tbz", "tbnz", "cmp", "1534", "15d0"]):
        print(line)
PY
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_init.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_init.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
