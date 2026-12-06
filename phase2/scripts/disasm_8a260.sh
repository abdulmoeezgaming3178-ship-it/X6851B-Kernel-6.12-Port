#!/bin/bash
set -e
echo "=== 1. Disassemble 0x8a260 - 0x8a440 in libsrv_um.so ==="
llvm-objdump-19 -d --start-address=0x8a260 --stop-address=0x8a440 /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so
echo "=== 2. Check strings referenced around 0x8a260 - 0x8a4a0 ==="
python3 - << 'EOF'
data = open('/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/libsrv_um.so', 'rb').read()
def s(off):
    end = data.find(b'\x00', off)
    return data[off:end].decode('latin1', errors='replace')
for name, off in [
    ('89504/8950c', 0x24ac8),
    ('89538/89540', 0x3c5e9),
    ('89570/89578', 0x341c1),
    ('8a448/8a45c', 0x45cc7),
    ('8a44c/8a460', 0x37932),
    ('8a450/8a464', 0x31105),
    ('8a454/8a468', 0x26838),
    ('8a458/8a46c', 0x41401),
]:
    print(f"{name} (0x{off:x}): {s(off)!r}")
EOF
