import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
python3 - << 'PY'
import subprocess, re
p = "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
data = open(p, "rb").read()
out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
secs = {{}}
for line in out.splitlines():
    m = re.search(r"(\\.rodata\\S*)\\s+PROGBITS\\s+[0-9a-f]+\\s+([0-9a-f]+)\\s+([0-9a-f]+)", line)
    if m: secs[m.group(1)] = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
sec = secs[".rodata"]
def gs(off):
    e = sec.find(b"\\x00", off)
    return sec[off:e].decode("utf-8", errors="replace")

print("=== A15 get_md_img_type ===")
print(subprocess.check_output(["llvm-objdump-19", "-dr", "--disassemble-symbols=get_md_img_type", p], text=True))

print("=== A15 collect_lk_boot_arguments (key lookups & hdr_tbl_inf) ===")
dis = subprocess.check_output(["llvm-objdump-19", "-dr", "--start-address=0xc18", "--stop-address=0x15b0", p], text=True)
for l in dis.splitlines():
    m = re.search(r"\\.rodata\\+0x([0-9a-f]+)", l)
    if m and "ADD_ABS_LO12" in l:
        print(f"{{l}}  /* {{gs(int(m.group(1),16))!r}} */")
    elif any(k in l for k in ["CALL26", "ldr", "str", "hdr_tbl", "0xc0", "0xc4", "0xf0"]):
        if any(k in l for k in ["CALL26", ".bss+0xc0", ".bss+0xc4", ".bss+0xf0", "sp, #0x"]):
            print(l)
PY
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_a15.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_a15.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
