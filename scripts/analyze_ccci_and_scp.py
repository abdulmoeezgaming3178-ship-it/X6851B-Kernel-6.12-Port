import subprocess, pathlib

B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
sh = f"""#!/bin/bash
A15_CCCI="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A16_CCCI="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_md_all.ko"
A15_HF="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A16_HF="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"
A16_SH="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko"
A15_SH="{B}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko"
A16_SCP="{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/scp.ko"

echo "=== A15 callers of ccci_md_set_boot_data ==="
llvm-objdump-19 -dr "$A15_CCCI" | grep -B 30 -A 10 "ccci_md_set_boot_data" | head -n 60

echo "=== A16 callers of ccci_md_set_boot_data ==="
llvm-objdump-19 -dr "$A16_CCCI" | grep -B 30 -A 10 "ccci_md_set_boot_data" | head -n 60

echo "=== A16 ccci_fsm_ioctl 0x43xx / boot_data check ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A16_CCCI" | grep -B 20 -A 10 "4334\\|4335\\|4336\\|4337\\|4338\\|ccci_md_set_boot_data" | head -n 80

echo "=== A15 ccci_fsm_ioctl 0x43xx / boot_data check ==="
llvm-objdump-19 -dr --disassemble-symbols=ccci_fsm_ioctl "$A15_CCCI" | grep -B 20 -A 10 "4334\\|4335\\|4336\\|4337\\|4338\\|ccci_md_set_boot_data" | head -n 80

echo "=== A16 sensorhub mem_id / ipi calls ==="
llvm-objdump-19 -dr "$A16_SH" | grep -B 8 "R_AARCH64_CALL26.*mtk_ipi_register\\|scp_get_reserve_mem\\|get_scp_dram_region" | head -n 80

echo "=== A15 sensorhub mem_id / ipi calls ==="
llvm-objdump-19 -dr "$A15_SH" | grep -B 8 "R_AARCH64_CALL26.*mtk_ipi_register\\|scp_get_reserve_mem\\|get_scp_dram_region" | head -n 80

echo "=== A16 scp.ko DT property strings ==="
strings "$A16_SCP" | grep -E "send-table|recv-table|scp-feature|scp-mem|mbox|twohart|core-nums|send_table|recv_table" | sort -u

echo "=== Check /root/gpu_src/mtk_gpu_hdrs for hf_manager or ccci ==="
find /root/gpu_src -name "*hf_manager*" -o -name "*ccci*ioctl*" 2>/dev/null
"""
pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\diff_ccci2.sh").write_text(sh, newline="\n")
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "bash", f"{B}/scripts/diff_ccci2.sh"], capture_output=True, text=True)
out = pathlib.Path(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\analysis\ccci_scp_audit.txt")
out.write_text(res.stdout, encoding="utf-8")
print(res.stdout[:15000])
