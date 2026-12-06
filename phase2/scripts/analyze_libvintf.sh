#!/usr/bin/env bash
set -euo pipefail
VINTF=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libvintf.so
echo "=== gkiAndroidReleaseToLevel symbols ==="
llvm-nm-19 -C -D "$VINTF" 2>/dev/null | grep -iE "gkiAndroidRelease|kernelLevel|fetchKernel|KernelInfo" | head -n 30 || true
echo "=== Disassemble gkiAndroidReleaseToLevel ==="
SYM=$(llvm-nm-19 -D "$VINTF" | grep "gkiAndroidReleaseToLevel" | awk '{print $3}' | head -n 1)
echo "SYM=$SYM"
if [ -n "$SYM" ]; then
  llvm-objdump-19 -d --disassemble-symbols="$SYM" "$VINTF"
fi
echo "=== Strings around android15 / android16 / gkiAndroidRelease ==="
strings "$VINTF" | grep -E "android1[0-9]|gkiAndroidRelease|Convert Android" | head -n 30
