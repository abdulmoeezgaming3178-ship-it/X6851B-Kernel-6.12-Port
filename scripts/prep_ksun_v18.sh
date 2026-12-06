#!/usr/bin/env bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
KSU_DIR="$BASE/builds/phase1_stock612_v18/_ksu"
mkdir -p "$KSU_DIR"

REL="https://github.com/KernelSU-Next/KernelSU-Next/releases/download/v3.4.2"
if [ ! -f "$KSU_DIR/ksud" ]; then
    echo "Downloading ksud-x86_64-unknown-linux-musl..."
    curl -fSL "$REL/ksud-x86_64-unknown-linux-musl" -o "$KSU_DIR/ksud"
    chmod +x "$KSU_DIR/ksud"
fi
if [ ! -f "$KSU_DIR/aarch64_android16-6.12_kernelsu.ko" ]; then
    echo "Downloading aarch64_android16-6.12_kernelsu.ko..."
    curl -fSL "$REL/aarch64_android16-6.12_kernelsu.ko" -o "$KSU_DIR/aarch64_android16-6.12_kernelsu.ko"
fi

echo "=== 1. ksud boot-patch --help ==="
"$KSU_DIR/ksud" boot-patch --help || true

echo "=== 2. Check kernelsu.ko vermagic & module_layout ==="
strings "$KSU_DIR/aarch64_android16-6.12_kernelsu.ko" | grep -E 'vermagic=|scmversion=' | head -n 5
llvm-readelf-19 -s "$KSU_DIR/aarch64_android16-6.12_kernelsu.ko" | grep -E 'this_module|module_layout' | head -n 10
python3 - <<'PY'
import subprocess
ko = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v18/_ksu/aarch64_android16-6.12_kernelsu.ko"
symvers = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612"
# Check __versions CRCs against stock612 symvers
sv = {}
for l in open(symvers):
    p = l.split()
    if len(p) >= 2:
        sv[p[1]] = int(p[0], 16)
subprocess.run(["llvm-objcopy-19", "--dump-section", "__versions=/tmp/ksu_vers.bin", ko], check=True)
b = open("/tmp/ksu_vers.bin", "rb").read()
import struct
miss, mism, tot = [], [], 0
for i in range(0, len(b), 64):
    crc = struct.unpack_from("<I", b, i)[0]
    name = b[i+8:i+64].split(b"\x00", 1)[0].decode("ascii", "ignore")
    if not name: continue
    tot += 1
    if name not in sv:
        miss.append((name, hex(crc)))
    elif sv[name] != crc:
        mism.append((name, hex(crc), hex(sv[name])))
print(f"kernelsu.ko ABI check vs stock 6.12.38: total={tot}, missing={len(miss)}, mismatch={len(mism)}")
if miss: print("  missing:", miss[:10])
if mism: print("  mismatch:", mism[:10])
PY
