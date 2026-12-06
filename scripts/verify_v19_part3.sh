#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
A16_VCU="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"
A15_VCU="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"
A16_ELL="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko"
A16_TNEK="$BASE/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/tnek.ko"
A16_CCCI="$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
A15_CCCI="$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"

echo "=== 1. FULL A16 elliptic-ultrasound.ko .init.text ==="
llvm-objdump-19 -dr --section=.init.text "$A16_ELL"

echo ""
echo "=== 2. VCU struct share_obj offsets (id, share_buf, len) in A16 vs A15 ==="
echo "--- A16 VCU_SET_OBJECT (0x2f10..0x3048) ---"
llvm-objdump-19 -dr --start-address=0x2f10 --stop-address=0x3048 "$A16_VCU"
echo "--- A16 VCU_GET_LOG_OBJECT copy_to_user (0x3960..0x3a30) ---"
llvm-objdump-19 -dr --start-address=0x3960 --stop-address=0x3a30 "$A16_VCU"
echo "--- A15 VCU_SET_OBJECT (find 0x40587600) ---"
python3 - <<'PY'
import subprocess
for label, p, needle in [
    ("A15", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko", "0xc058"),
    ("A15_SET", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko", "0x4058"),
    ("A16_GET", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko", "0xc048"),
]:
    out = subprocess.check_output(["llvm-objdump-19", "-dr", "--disassemble-symbols=mtk_vcu_unlocked_ioctl", p], text=True)
    lines = out.splitlines()
    print(f"*** {label} searching {needle} ***")
    for i, ln in enumerate(lines):
        if needle in ln:
            print(f"  Hit at line {i}: {ln}")
            for j in range(max(0, i-2), min(len(lines), i+10)):
                print("   ", lines[j])
    # Also find every copy_from_user / copy_to_user with size 0x48 or 0x58
    print(f"*** {label} copy_from/to_user with 0x48/0x58 ***")
    for i, ln in enumerate(lines):
        if "copy_from_user" in ln or "copy_to_user" in ln:
            ctx = "\n".join(lines[max(0,i-4):min(len(lines),i+25)])
            if "#0x48" in ctx or "#0x58" in ctx:
                print(f"--- around line {i} ---")
                print(ctx)
PY

echo ""
echo "=== 3. CCCI strings & relocs in collect_lk_boot_arguments + get_md_img_type ==="
python3 - <<'PY'
import subprocess, re
def dump_rodata_str(ko, sec, off):
    out = subprocess.check_output(["llvm-objdump-19", "-s", f"--section={sec}", ko], text=True)
    # quick ELF read via python
    data = open(ko, "rb").read()
    # use readelf -S
    secs = subprocess.check_output(["readelf", "-WS", ko], text=True)
    for ln in secs.splitlines():
        parts = ln.split()
        if sec in parts:
            idx = parts.index(sec)
            # name type addr off size
            foff = int(parts[idx+3], 16)
            fsize = int(parts[idx+4], 16)
            chunk = data[foff+off:foff+fsize]
            end = chunk.find(b'\x00')
            return chunk[:end].decode('latin1', errors='replace')
    return "?"

for label, ko in [("A16", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"),
                  ("A15", "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko")]:
    print(f"=== {label} get_md_img_type relocs ===")
    print(subprocess.check_output(["llvm-objdump-19", "-dr", "--disassemble-symbols=get_md_img_type", ko], text=True))
    print(f"=== {label} mtk_ccci_find_args_val calls in collect_lk_boot_arguments ===")
    out = subprocess.check_output(["llvm-objdump-19", "-dr", "--disassemble-symbols=collect_lk_boot_arguments", ko], text=True)
    lines = out.splitlines()
    for i, ln in enumerate(lines):
        if "mtk_ccci_find_args_val" in ln:
            # look backwards for .rodata
            s = "?"
            for k in range(i-1, max(0, i-25), -1):
                m = re.search(r"R_AARCH64_ADD_ABS_LO12_NC\s+(\.rodata[^\s+]*)(?:\+0x([0-9a-f]+))?", lines[k])
                if m:
                    sec = m.group(1)
                    off = int(m.group(2), 16) if m.group(2) else 0
                    s = dump_rodata_str(ko, sec, off)
                    break
            print(f"  line {i}: tag='{s}' -> {lines[i-1].strip()}")
PY

echo ""
echo "=== 4. FULL A16 tnek_create_node (0xa0..0x1b8) ==="
llvm-objdump-19 -dr --start-address=0xa0 --stop-address=0x1b8 "$A16_TNEK"
