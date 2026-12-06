import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A15_CCCI="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"

echo "=== A15 call to 64dc (ccci_md_set_boot_data) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A15_CCCI" | grep -B 35 -A 15 "<ccci_md_set_boot_data>"
echo "=== A16 call to 23414 (ccci_md_set_boot_data) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -B 35 -A 15 "<ccci_md_set_boot_data>"

echo "=== A15 ccci_fsm_ioctl 0x43xx switch values ==="
llvm-objdump-19 -d --disassemble-symbols=ccci_fsm_ioctl "$A15_CCCI" | grep -B 2 -A 2 "4334\\|4335\\|4336\\|4337\\|4338\\|4339\\|433a\\|433b\\|433c\\|433d\\|433e\\|433f\\|4340\\|4341\\|4342\\|4343\\|4344\\|4345\\|4346\\|4347\\|4348\\|4349\\|434a\\|434b\\|434c\\|434d\\|434e\\|434f\\|4350\\|4351\\|4352\\|4353\\|4354\\|4355\\|4356" | head -n 90
echo "=== A16 ccci_fsm_ioctl 0x43xx switch values ==="
llvm-objdump-19 -d --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -B 2 -A 2 "4334\\|4335\\|4336\\|4337\\|4338\\|4339\\|433a\\|433b\\|433c\\|433d\\|433e\\|433f\\|4340\\|4341\\|4342\\|4343\\|4344\\|4345\\|4346\\|4347\\|4348\\|4349\\|434a\\|434b\\|434c\\|434d\\|434e\\|434f\\|4350\\|4351\\|4352\\|4353\\|4354\\|4355\\|4356" | head -n 90
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci4.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci4.sh"], capture_output=True, text=True)
print(res.stdout[:14000])
