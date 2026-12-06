import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
python3 - << 'PY'
import subprocess, re
for tag, fn, p in [
    ("A15", "fsm_md_data_ioctl", "{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"),
    ("A16", "ccci_fsm_ioctl", "{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"),
]:
    dis = subprocess.check_output(["llvm-objdump-19", "-dr", f"--disassemble-symbols={{fn}}", p], text=True).splitlines()
    print(f"=== {{tag}} {{fn}} ({{len(dis)}} lines) ===")
    # print all lines that construct 0x....43.. or call ccci_md_set_boot_data or mention 6ea9/a7e4/11fab/4cf7
    for i, l in enumerate(dis):
        if any(k in l for k in ["6ea9", "a7e4", "11fab", "4cf7", "ccci_md_set_boot_data", "0x433", "0x434", "0x435", "0x436", "0x437", "0x431", "0x432"]):
            if "mov" in l or "6ea9" in l or "a7e4" in l or "11fab" in l or "4cf7" in l or "ccci_md_set_boot_data" in l:
                ctx = " | ".join(x.strip() for x in dis[max(0,i-1):min(len(dis),i+4)])
                print(f"  L{{i}}: {{ctx[:220]}}")
PY
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci9.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci9.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
