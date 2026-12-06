#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "============================================================"
echo "1. mtk-vcu.ko: A15 vs A16 ioctl cmds (0xc058760a!)"
echo "============================================================"
for ver in stock_a15 stock_a16; do
    ko="$BASE/$ver/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcu.ko"
    echo "--- $ver mtk-vcu.ko ioctl functions ---"
    llvm-nm-19 "$ko" | grep -iE 'ioctl|vcu_get_object|ipi' | head -n 25
    echo "--- $ver mtk_vcu_unlocked_ioctl / compat_ioctl cmd constants ---"
    llvm-objdump-19 -d --disassemble-symbols=mtk_vcu_unlocked_ioctl "$ko" 2>/dev/null | grep -E '760|761|762|0xc0|0x40|0x80|mov\s+w|movk\s+w' | head -n 50 || true
    echo "--- $ver vcu_compat_ioctl ---"
    llvm-objdump-19 -d --disassemble-symbols=mtk_vcu_unlocked_compat_ioctl "$ko" 2>/dev/null | grep -E '760|761|762|mov\s+w|movk\s+w' | head -n 50 || true
done

echo "============================================================"
echo "2. ccci_util_lib.ko: A15 vs A16 md_type / get_md_img_type / lk_tag parsing"
echo "============================================================"
for ver in stock_a15 stock_a16; do
    ko="$BASE/$ver/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko"
    echo "--- $ver ccci_util_lib.ko get_md_img_type & md_chk_hdr symbols ---"
    llvm-nm-19 "$ko" | grep -iE 'get_md_img_type|md_chk_hdr|lk_tag|md_type|ccci_util_fo_init|load_img' | head -n 25
done
echo "--- A16 ccci_util_lib.ko where .bss+0x15d0 (md_img_type) & .bss+0x1534 are written ---"
llvm-objdump-19 -dr "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_util_lib.ko" | grep -B 4 -A 4 -E '\.bss\+0x15d0|\.bss\+0x1534' | head -n 70

echo "============================================================"
echo "3. tnek.ko: A15 vs A16 tnek_read size check"
echo "============================================================"
for ver in stock_a15 stock_a16; do
    ko="$BASE/$ver/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/tnek.ko"
    [ ! -f "$ko" ] && ko="$BASE/$ver/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/tnek.ko"
    echo "--- $ver tnek_read ---"
    llvm-objdump-19 -d --disassemble-symbols=tnek_read "$ko" 2>/dev/null | head -n 45 || true
done

echo "============================================================"
echo "4. elliptic-ultrasound.ko: A15 vs A16 read/ioctl & fm_ops_read check"
echo "============================================================"
for ver in stock_a15 stock_a16; do
    ko="$BASE/$ver/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/elliptic-ultrasound.ko"
    echo "--- $ver elliptic-ultrasound.ko symbols ---"
    llvm-nm-19 "$ko" | grep -iE 'read|write|ioctl|poll' | head -n 20
    llvm-objdump-19 -d --disassemble-symbols=device_read "$ko" 2>/dev/null | head -n 40 || true
done
echo "--- A16 fmradio_drv_mt6631_6635.ko fm_ops_read ---"
llvm-objdump-19 -d --disassemble-symbols=fm_ops_read "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/fmradio_drv_mt6631_6635.ko" 2>/dev/null | head -n 45 || true
