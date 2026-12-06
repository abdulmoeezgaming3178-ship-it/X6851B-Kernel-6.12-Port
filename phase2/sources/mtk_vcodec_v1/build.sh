#!/bin/bash
set -euo pipefail

SRC="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1"
KDIR="/root/gki612"
SYMVERS="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612"

build_one() {
    local kind="$1"
    local ko="mtk-vcodec-${kind}.ko"
    local bld="/root/build_vcodec_v1_${kind}"
    echo "================ Building $ko ================"
    mkdir -p "$bld"
    cp -au "$SRC/." "$bld/"
    cp -u "$SRC/Kbuild.${kind}" "$bld/Kbuild"
    rm -f "$bld/Makefile"
    make -C "$KDIR" M="$bld" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules
    llvm-strip --strip-debug -o "$SRC/$ko" "$bld/$ko"
    TRAPS=$(llvm-objdump-19 -d "$SRC/$ko" | grep -c 'brk.*#0x55' || true)
    echo "$ko UBSAN brk count: $TRAPS"
    test "$TRAPS" -eq 0
    ls -lh "$SRC/$ko"
}

TARGET="${1:-all}"
if [ "$TARGET" = "dec" ] || [ "$TARGET" = "all" ]; then
    build_one dec
fi
if [ "$TARGET" = "enc" ] || [ "$TARGET" = "all" ]; then
    build_one enc
fi
