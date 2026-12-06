import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
python3 - << 'PY'
import subprocess, re

for tag, p in [("A15", "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"),
               ("A16", "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko")]:
    data = open(p, "rb").read()
    out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
    secs = {{}}
    for line in out.splitlines():
        m = re.search(r"(\\.rodata\\S*)\\s+PROGBITS\\s+[0-9a-f]+\\s+([0-9a-f]+)\\s+([0-9a-f]+)", line)
        if m:
            secs[m.group(1)] = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
    print(f"=== {{tag}} set_soc_md_rt_rat_str string refs & check_rat_at_md_img ===")
    sec_name = ".rodata.str1.1" if ".rodata.str1.1" in secs else ".rodata"
    sec = secs[sec_name]
    def gstr(off):
        e = sec.find(b"\\x00", off)
        return sec[off:e].decode("utf-8", errors="replace")
    dis = subprocess.check_output(["llvm-objdump-19", "-dr", "--disassemble-symbols=set_soc_md_rt_rat_str", p], text=True)
    for l in dis.splitlines():
        m = re.search(r"\\.rodata\\S*\\+0x([0-9a-f]+)", l)
        if m and "ADD_ABS_LO12" in l:
            s = gstr(int(m.group(1), 16))
            print(f"  {{l.strip()}}  /* {{s!r}} */")
    # Also check .rodata table at 0x6c0 (A16) or 0x4808 (A15)
    if tag == "A16":
        r = secs[".rodata"]
        import struct
        tbl = struct.unpack_from("<15I", r, 0x6c0)
        print("  A16 md_type->rat table (.rodata+0x6c0):", [hex(x) for x in tbl])
    else:
        r = secs[".rodata"]
        import struct
        tbl = struct.unpack_from("<15I", r, 0x4808)
        print("  A15 md_type->rat table (.rodata+0x4808):", [hex(x) for x in tbl])
PY
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_rat2.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_rat2.sh"], capture_output=True, text=True)
print(res.stdout[:12000])
