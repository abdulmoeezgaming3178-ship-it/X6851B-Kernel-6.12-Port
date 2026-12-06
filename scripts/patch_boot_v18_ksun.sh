#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
V8="$BASE/builds/phase1_stock612_v8"
V18="$BASE/builds/phase1_stock612_v18"
KSU="$V18/_ksu"
mkdir -p "$V18"

echo "=== 1. Patching boot_612_v1.img with KernelSU-Next v3.4.2 (--allow-shell) ==="
"$KSU/ksud" boot-patch \
  -b "$V8/boot_612_v1.img" \
  -m "$KSU/aarch64_android16-6.12_kernelsu.ko" \
  --kmi android16-6.12 \
  --allow-shell \
  -o "$V18" \
  --out-name "boot_612_v18_ksun.img"

ls -la "$V18/boot_612_v18_ksun.img"
sha256sum "$V18/boot_612_v18_ksun.img"
