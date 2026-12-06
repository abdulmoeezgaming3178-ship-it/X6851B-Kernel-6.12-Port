import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A15_CCCI="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A15_HF="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A16_HF="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A15_SH="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko"
A16_SH="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko"

echo "=== A15 ccci_md_set_boot_data ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_md_set_boot_data "$A15_CCCI"
echo "=== A16 ccci_md_set_boot_data ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_md_set_boot_data "$A16_CCCI"

echo "=== A15 ccci_fsm_ioctl (boot_data caller) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A15_CCCI" | grep -B 20 -A 15 "ccci_md_set_boot_data"
echo "=== A16 ccci_fsm_ioctl (boot_data caller) ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -B 20 -A 15 "ccci_md_set_boot_data"

echo "=== A15 hf_manager_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=hf_manager_ioctl "$A15_HF" | head -n 90
echo "=== A16 hf_manager_ioctl ==="
llvm-objdump-19 -dr --disassemble-symbols=hf_manager_ioctl "$A16_HF" | head -n 90

echo "=== A15 sensorhub ipi_comm_init ==="
llvm-objdump-19 -dr --disassemble-symbols=ipi_comm_init "$A15_SH" | head -n 70
echo "=== A16 sensorhub ipi_comm_init ==="
llvm-objdump-19 -dr --disassemble-symbols=ipi_comm_init "$A16_SH" | head -n 70
"""
p = pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci_hf.sh")
p.write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci_hf.sh"], capture_output=True, text=True)
out_p = pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\analysis\ccci_hf_sh_diff.txt")
out_p.write_text(res.stdout, encoding="utf-8")
print(f"Wrote {len(res.stdout)} chars to {out_p}")
print(res.stdout[:12000])
