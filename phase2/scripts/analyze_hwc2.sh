#!/usr/bin/env bash
set -euo pipefail
HWC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/hwcomposer.mtk_common.so

echo "=== 1. DrmDevice::queryValidLayer(void*) ==="
llvm-objdump-19 -d --start-address=0xe80c4 --stop-address=0xe8290 "$HWC"

echo "=== 2. DrmHrt::queryValidLayer() ==="
llvm-objdump-19 -d --start-address=0xfcb1c --stop-address=0xfcbc4 "$HWC"

echo "=== 3. HrtCommon::run() ==="
llvm-objdump-19 -d --start-address=0xdc260 --stop-address=0xdc50c "$HWC"

echo "=== 4. DrmHrt::fillDispLayer() ==="
llvm-objdump-19 -d --start-address=0xfbd40 --stop-address=0xfc0e0 "$HWC"
