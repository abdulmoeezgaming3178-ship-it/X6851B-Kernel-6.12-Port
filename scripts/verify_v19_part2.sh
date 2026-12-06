#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A16_VCU="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"
A15_VCU="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"
A16_ELL="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko"
A15_ELL="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko"
A16_FM="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/fmradio_drv_mt6631_6635.ko"
A16_TNEK_VB="$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/tnek.ko"
A16_TNEK_DLKM="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/tnek.ko"
A15_TNEK_VB="$BASE/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/tnek.ko"
A16_CCCI="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A15_CCCI="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A16_SCP="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_fsm_scp.ko"
A15_SCP="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_fsm_scp.ko"

echo "=== A. ELLIPTIC init_module (full) & relocs ==="
llvm-objdump-19 -dr --disassemble-symbols=init_module "$A16_ELL"
echo "--- A15 elliptic init_module ---"
llvm-objdump-19 -dr --disassemble-symbols=init_module "$A15_ELL" | head -n 90
echo "--- A15 elliptic_data_io_initialize (IPI IDs!) ---"
llvm-objdump-19 -dr --disassemble-symbols=elliptic_data_io_initialize "$A15_ELL" | head -n 80

echo ""
echo "=== B. FMRADIO chrdev registration around 0xd0c4 ==="
llvm-objdump-19 -dr --start-address=0xd050 --stop-address=0xd2f0 "$A16_FM"

echo ""
echo "=== C. VCU ALL ioctl cmd constants in A15 vs A16 mtk-vcu.ko ==="
python3 - <<'PY'
import subprocess, re

def extract_vcu_cmds(path, sym):
    out = subprocess.check_output(["llvm-objdump-19", "-d", f"--disassemble-symbols={sym}", path], text=True)
    lines = out.splitlines()
    regs = {}
    cmds = set()
    for ln in lines:
        m = re.search(r"mov\s+w(\d+),\s+#0x([0-9a-f]+)", ln)
        if m:
            regs[m.group(1)] = int(m.group(2), 16)
        m2 = re.search(r"movk\s+w(\d+),\s+#0x([0-9a-f]+),\s+lsl #16", ln)
        if m2:
            r = m2.group(1)
            val = (int(m2.group(2), 16) << 16) | regs.get(r, 0)
            regs[r] = val
            if ((val >> 8) & 0xff) == 0x76 or ((val >> 8) & 0xff) == 0x89:
                cmds.add(val)
    return sorted(cmds)

for label, p in [("A15", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"),
                 ("A16", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko")]:
    for sym in ["mtk_vcu_unlocked_ioctl", "mtk_vcu_unlocked_compat_ioctl"]:
        cmds = extract_vcu_cmds(p, sym)
        print(f"--- {label} {sym} ---")
        for c in cmds:
            if ((c >> 8) & 0xff) == 0x76:
                print(f"  0x{c:08x} (dir={(c>>30)&3} sz=0x{(c>>16)&0x3fff:x} nr=0x{c&0xff:02x})")
            else:
                # negated switch base
                neg = (-c) & 0xffffffff
                print(f"  switch_neg 0x{c:08x} -> base 0x{neg:08x} (dir={(neg>>30)&3} sz=0x{(neg>>16)&0x3fff:x} nr=0x{neg&0xff:02x})")
PY
echo "--- A15 mtk_vcu_unlocked_compat_ioctl ---"
llvm-objdump-19 -d --disassemble-symbols=mtk_vcu_unlocked_compat_ioctl "$A15_VCU" | head -n 90

echo ""
echo "=== D. A16 vs A15 mtk-vcu share_obj copy sizes in VCU_SET_OBJECT(2e58), VCU_GET_OBJECT(31f0?), VCU_GET_LOG_OBJECT(3200) ==="
llvm-objdump-19 -dr --start-address=0x2e48 --stop-address=0x2f20 "$A16_VCU"
echo "--- A16 around 0x31e0..0x3330 ---"
llvm-objdump-19 -dr --start-address=0x31e0 --stop-address=0x3330 "$A16_VCU"

echo ""
echo "=== E. CCCI collect_lk_boot_arguments (A16 from 0x8a0..0x1100 with relocs, and strings!) ==="
llvm-objdump-19 -dr --start-address=0x8a0 --stop-address=0xd50 "$A16_CCCI"
echo "--- A16 ccci_fsm_scp IPI IDs vs A15 ---"
echo "A16 ccci_fsm_scp:"
llvm-objdump-19 -dr "$A16_SCP" | grep -B 6 -A 2 "mtk_ipi_register" | head -n 50 || true
echo "A15 ccci_fsm_scp:"
llvm-objdump-19 -dr "$A15_SCP" | grep -B 6 -A 2 "mtk_ipi_register" | head -n 50 || true

echo ""
echo "=== F. TNEK locations & tnek_create_node / tnek_write A15 vs A16 ==="
ls -la "$A16_TNEK_VB" "$A16_TNEK_DLKM" 2>&1 || true
echo "--- A16 tnek_create_node ---"
llvm-objdump-19 -dr --disassemble-symbols=tnek_create_node "$A16_TNEK_VB" | head -n 80
echo "--- A15 tnek_create_node ---"
llvm-objdump-19 -dr --disassemble-symbols=tnek_create_node "$A15_TNEK_VB" | head -n 80
