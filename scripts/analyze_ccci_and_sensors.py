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
    if m: secs[m.group(1)] = data[int(m.group(2),16):int(m.group(2),16)+int(m.group(3),16)]
sec = secs[".rodata.str1.1"]
def gs(off):
    e = sec.find(b"\\x00", off)
    return sec[off:e].decode("utf-8", errors="replace")

print("=== A16 collect_lk_boot_arguments 0x760..0xaa0 ===")
dis = subprocess.check_output(["llvm-objdump-19", "-dr", "-j", ".init.text", "--start-address=0x760", "--stop-address=0xa60", p], text=True)
for l in dis.splitlines():
    m = re.search(r"\\.rodata\\.str1\\.1\\+0x([0-9a-f]+)", l)
    if m: print(f"{{l}}  /* {{gs(int(m.group(1),16))!r}} */")
    elif any(k in l for k in ["CALL26", "1534", "15d0", "1554", "153c", "15b8", "cmp", "cbz", "cbnz", "tbz", "tbnz", "b."]):
        print(l)
PY

echo "=== sensors.mediatek.V2.0.so ioctl calls & HF_MANAGER strings ==="
strings "{B}/analysis/sensors.mediatek.V2.0.so" | grep -i -E "hf_manager|ioctl|sensor_list|ready|cust|config|fail" | sort -u | head -n 45
llvm-objdump-19 -dr "{B}/analysis/sensors.mediatek.V2.0.so" | grep -B 6 "bl.*<ioctl" | head -n 80
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_and_sensors.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_and_sensors.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
