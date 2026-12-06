import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

def find_str_off(ko_path, needle):
    # find section and offset of needle in .ko via llvm-readelf / python
    res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "llvm-readelf-19", "-S", ko_path], capture_output=True, text=True)
    # simpler: use python in wsl with pyelftools or llvm-objcopy -O binary --only-section
    return res.stdout

sh = f"""#!/bin/bash
A15_CCCI="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

python3 - << 'PY'
import subprocess, re
for tag, p in [("A15", "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"),
               ("A16", "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko")]:
    data = open(p, "rb").read()
    # find section offsets with readelf
    out = subprocess.check_output(["llvm-readelf-19", "-SW", p], text=True)
    for line in out.splitlines():
        if ".rodata" in line:
            parts = line.split()
            idx = [i for i,x in enumerate(parts) if x.startswith(".rodata")][0]
            name = parts[idx]
            off = int(parts[idx+3], 16)
            sz = int(parts[idx+4], 16)
            sec = data[off:off+sz]
            for s in [b"CCCI_IOC_SET_BOOT_DATA", b"ccci_set_md_boot_data"]:
                pos = sec.find(s)
                if pos != -1:
                    print(f"{{tag}} {{name}}+0x{{pos:x}} : {{s.decode()}}")
PY

echo "=== A15 fsm_md_data_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=fsm_md_data_ioctl "$A15_CCCI" | head -n 120
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci6.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci6.sh"], capture_output=True, text=True)
print(res.stdout[:12000])
