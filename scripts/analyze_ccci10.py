import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
python3 - << 'PY'
import subprocess
for tag, p, saddr, eaddr in [
    ("A15", "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko", "0x276f0", "0x29500"),
    ("A16", "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko", "0x23668", "0x25400"),
]:
    dis = subprocess.check_output(["llvm-objdump-19", "-dr", f"--start-address={{saddr}}", f"--stop-address={{eaddr}}", p], text=True).splitlines()
    print(f"=== {{tag}} ioctl ({{len(dis)}} lines) ===")
    for i, l in enumerate(dis):
        if any(k in l for k in ["6ea9", "a7e4", "11fab", "4cf7", "ccci_md_set_boot_data", "0x4040", "0x4030", "0x4034", "0x4038", "0x403c", "0x4044", "0x4048", "0x404c", "0x4050", "4322", "4323", "4324", "4325", "4326", "4327", "4328", "4329"]):
            print(f"  L{{i}}: {{l}}")
            for k in range(max(0,i-3), min(len(dis),i+6)):
                if k != i: print(f"       {{dis[k]}}")
            print("  ---")
PY
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci10.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci10.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
