#!/usr/bin/env bash
set -euo pipefail

export PATH="/usr/local/bin:$PATH"
SRC_WIN="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/gud_510/510"
OUT_WIN="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out"
BUILD_DIR="/root/build_gud_510"

rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR" "$OUT_WIN"
cp -r "$SRC_WIN" "$BUILD_DIR/510"

# Clean line endings in copied sources
find "$BUILD_DIR/510" -type f -exec sed -i 's/\r$//' {} +

echo "=== Building Kinibi 510 mcDrvModule.ko against GKI 6.12.38-android16-5 ==="
make -C /root/gki612 \
    M="$BUILD_DIR/510/MobiCoreDriver" \
    GUD_ROOT_FOLDER="$BUILD_DIR/510" \
    ARCH=arm64 \
    LLVM=1 \
    LLVM_IAS=1 \
    KBUILD_MODPOST_WARN=0 \
    -j"$(nproc)" \
    modules

KO="$BUILD_DIR/510/MobiCoreDriver/mcDrvModule.ko"
ls -lh "$KO"
cp "$KO" "$OUT_WIN/mcDrvModule.debug.ko"
llvm-strip --strip-debug -o "$OUT_WIN/mcDrvModule.ko" "$KO"
ls -lh "$OUT_WIN/mcDrvModule.ko"

echo "=== modinfo mcDrvModule.ko ==="
modinfo "$OUT_WIN/mcDrvModule.ko"
