#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Locate modules in stock_a16 & stock_a15 ==="
A16_VCU=$(find "$BASE/stock_a16" -name "mtk-vcu.ko" | head -n 1)
A15_VCU=$(find "$BASE/stock_a15" -name "mtk-vcu.ko" | head -n 1)
A16_ELL=$(find "$BASE/stock_a16" -name "*elliptic*.ko" | head -n 1)
A15_ELL=$(find "$BASE/stock_a15" -name "*elliptic*.ko" | head -n 1)
A16_FM=$(find "$BASE/stock_a16" -name "*fmradio*.ko" | head -n 1)
A15_FM=$(find "$BASE/stock_a15" -name "*fmradio*.ko" | head -n 1)
A16_TNEK=$(find "$BASE/stock_a16" -name "tnek.ko" | head -n 1)
A15_TNEK=$(find "$BASE/stock_a15" -name "tnek.ko" | head -n 1)
A16_CCCI=$(find "$BASE/stock_a16" -name "ccci_util_lib.ko" | head -n 1)
A15_CCCI=$(find "$BASE/stock_a15" -name "ccci_util_lib.ko" | head -n 1)
A16_SCP=$(find "$BASE/stock_a16" -name "ccci_fsm_scp.ko" | head -n 1)
A15_SCP=$(find "$BASE/stock_a15" -name "ccci_fsm_scp.ko" | head -n 1)

for v in A16_VCU A15_VCU A16_ELL A15_ELL A16_FM A15_FM A16_TNEK A15_TNEK A16_CCCI A15_CCCI A16_SCP A15_SCP; do
    echo "$v=${!v}"
done

echo ""
echo "=== 2. Check VCU ioctls in v3avpud.mt6855 & libvpudv3a_vcodec.so (ARM32/Thumb disasm around ioctl) ==="
llvm-objdump-19 -d "$BASE/analysis/v3avpud.mt6855" | grep -B 12 -A 3 "ioctl" | head -n 100 || true
echo "--- libvpudv3a_vcodec.so ioctl callers ---"
llvm-objdump-19 -d "$BASE/analysis/libvpudv3a_vcodec.so" | grep -B 10 -A 2 "<ioctl@plt>" | head -n 120 || true

echo ""
echo "=== 3. Disassemble A16 vs A15 mtk-vcu.ko unlocked_ioctl & compat_ioctl ==="
echo "--- A16 mtk_vcu_unlocked_ioctl ---"
llvm-objdump-19 -d --disassemble-symbols=mtk_vcu_unlocked_ioctl "$A16_VCU" | head -n 160
echo "--- A16 mtk_vcu_unlocked_compat_ioctl ---"
llvm-objdump-19 -d --disassemble-symbols=mtk_vcu_unlocked_compat_ioctl "$A16_VCU" | head -n 120
echo "--- A15 mtk_vcu_unlocked_ioctl ---"
llvm-objdump-19 -d --disassemble-symbols=mtk_vcu_unlocked_ioctl "$A15_VCU" | head -n 160

echo ""
echo "=== 4. Disassemble A16 elliptic_ultrasound vs fmradio chrdev init ==="
echo "--- A16 elliptic_ultrasound symbols (chrdev/init/probe/cdev) ---"
llvm-nm-19 "$A16_ELL" | grep -iE "init|exit|major|chrdev|cdev|dev|probe|read|open|ioctl|class|elliptic" | head -n 60
echo "--- A16 elliptic relocs for chrdev/cdev/device_create ---"
llvm-objdump-19 -r "$A16_ELL" | grep -iE "chrdev|cdev|device_create|class" | head -n 40
echo "--- A16 elliptic init_module / elliptic_driver_init ---"
ELL_INIT=$(llvm-nm-19 "$A16_ELL" | awk '/ [tT] .*init/{print $3}' | head -n 5)
echo "ELL_INIT=$ELL_INIT"
for s in $ELL_INIT; do
    echo ">>> $s <<<"
    llvm-objdump-19 -d --disassemble-symbols="$s" "$A16_ELL" | head -n 120
done
echo "--- A16 fmradio relocs for chrdev/cdev/device_create ---"
llvm-objdump-19 -r "$A16_FM" | grep -iE "chrdev|cdev|device_create|class" | head -n 40
FM_INIT=$(llvm-nm-19 "$A16_FM" | awk '/ [tT] .*(init|setup|cdev)/{print $3}' | grep -iE "fm_cdev|fm_init|fm_env|mt6631|chrdev|probe" | head -n 8)
echo "FM_INIT=$FM_INIT"
for s in $FM_INIT; do
    echo ">>> $s <<<"
    llvm-objdump-19 -d --disassemble-symbols="$s" "$A16_FM" | head -n 90
done

echo ""
echo "=== 5. Disassemble A16 vs A15 tnek.ko ==="
echo "--- A16 tnek symbols ---"
llvm-nm-19 "$A16_TNEK"
echo "--- A16 tnek_read ---"
llvm-objdump-19 -d --disassemble-symbols=tnek_read "$A16_TNEK"
echo "--- A15 tnek_read ---"
llvm-objdump-19 -d --disassemble-symbols=tnek_read "$A15_TNEK"

echo ""
echo "=== 6. Disassemble A16 ccci_util_lib get_md_img_type & collect_lk_boot_arguments ==="
llvm-objdump-19 -d --disassemble-symbols=get_md_img_type "$A16_CCCI"
echo "--- A16 collect_lk_boot_arguments (relocs + first 200 lines) ---"
llvm-objdump-19 -d --disassemble-symbols=collect_lk_boot_arguments "$A16_CCCI" | head -n 200
echo "--- A15 collect_lk_boot_arguments (first 200 lines) ---"
llvm-objdump-19 -d --disassemble-symbols=collect_lk_boot_arguments "$A15_CCCI" | head -n 200
