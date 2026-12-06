#!/bin/bash
set -euo pipefail

PVR_DIR="/root/build_pvr_115/pvr"
KDIR="/root/gki612"
OUT="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out"

echo "=== 1. Verifying pvr_bridge_k.c patch ==="
grep -n -C 5 "VM_MAYWRITE" "$PVR_DIR/services/server/env/linux/pvr_bridge_k.c"

echo "=== 2. Linking pvrsrvkm.ko (v11) ==="
make -C "$KDIR" M="$PVR_DIR" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules

cp "$PVR_DIR/pvrsrvkm.ko" "$OUT/pvrsrvkm.debug.ko"
llvm-strip --strip-debug -o "$OUT/pvrsrvkm.ko" "$PVR_DIR/pvrsrvkm.ko"
ls -lh "$OUT/pvrsrvkm.ko"

echo "=== 3. Verify UBSAN traps ==="
TRAPS=$(llvm-objdump-19 -d "$OUT/pvrsrvkm.ko" | grep -c 'brk.*#0x55' || true)
echo "UBSAN brk count: $TRAPS"
test "$TRAPS" -eq 0
