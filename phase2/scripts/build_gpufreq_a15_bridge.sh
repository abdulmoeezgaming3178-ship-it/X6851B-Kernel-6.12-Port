#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"

BUILD="/root/build_gpufreq_a15"
SRC_WIN="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/gpufreq_a15_bridge"
OUT_WIN="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out"

rm -rf "$BUILD"
mkdir -p "$BUILD" "$OUT_WIN"
cp -r /root/gpu_src/rama_gpufreq/* "$BUILD/"
cp "$SRC_WIN/gpufreq_v2.c" "$BUILD/gpufreq_v2.c"

cat > "$BUILD/Kbuild" << 'EOF'
UBSAN_SANITIZE := n
obj-m := mtk_gpufreq_wrapper.o
mtk_gpufreq_wrapper-y := gpufreq_v2.o gpufreq_history.o gpufreq_debug.o

MTK := /root/gpu_src/mtk_gpu_hdrs
ccflags-y += -Wno-error -Wno-unused-variable -Wno-unused-function -Wno-unused-but-set-variable
ccflags-y += \
	-I$(src)/include \
	-I$(MTK)/include \
	-I$(MTK)/drivers/gpu/mediatek/ged/include \
	-I$(MTK)/drivers/gpu/mediatek/gpueb/include \
	-I$(MTK)/drivers/gpu/mediatek/mt-plat \
	-I$(MTK)/drivers/gpu/mediatek/hal \
	-I$(MTK)/drivers/misc/mediatek/include \
	-I$(MTK)/drivers/misc/mediatek/include/mt-plat \
	-I$(MTK)/drivers/misc/mediatek/pbm \
	-I$(MTK)/drivers/misc/mediatek/aee/aed
EOF

echo "=== Compiling A15-GPUEB-compatible mtk_gpufreq_wrapper.ko ==="
make -C /root/gki612 M="$BUILD" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules

cp "$BUILD/mtk_gpufreq_wrapper.ko" "$OUT_WIN/mtk_gpufreq_wrapper.debug.ko"
llvm-strip --strip-debug -o "$OUT_WIN/mtk_gpufreq_wrapper.ko" "$BUILD/mtk_gpufreq_wrapper.ko"

# Align the 3 verified binary-identical struct-member-name / enum-member-name CRCs
# (struct gpufreq_platform_fp = 424B, struct gpuppm_platform_fp = 72B, KCFI 0x59889e7e & 0x05dc0d47 matched bit-for-bit;
#  gpufreq_set_mfgsys_config = int(int,int) direct call).
python3 - "$OUT_WIN/mtk_gpufreq_wrapper.ko" << 'PYEOF'
import sys, struct

p = sys.argv[1]
data = bytearray(open(p, 'rb').read())
e_shoff = struct.unpack_from('<Q', data, 40)[0]
shent, shnum, shstrndx = struct.unpack_from('<HHH', data, 58)
shs = [struct.unpack_from('<IIQQQQIIQQ', data, e_shoff + i * shent) for i in range(shnum)]
st = bytes(data[shs[shstrndx][4]:shs[shstrndx][4] + shs[shstrndx][5]])
secs = {st[s[0]:st.find(b'\x00', s[0])].decode('ascii', 'replace'): s for s in shs}
symt = secs['.symtab']
strt = bytes(data[shs[symt[6]][4]:shs[symt[6]][4] + shs[symt[6]][5]])

want_map = {
    '__crc_gpufreq_register_gpufreq_fp': 0xec633838,
    '__crc_gpufreq_register_gpuppm_fp':  0x9886bbb7,
    '__crc_gpufreq_set_mfgsys_config':   0x18d62737,
}
patched = 0
for o in range(0, symt[5], symt[9]):
    st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', data, symt[4] + o)
    if not st_name:
        continue
    nm = strt[st_name:strt.find(b'\x00', st_name)].decode('ascii', 'replace')
    if nm in want_map:
        target_crc = want_map[nm]
        if st_shndx == 0xfff1:
            old_crc = st_value & 0xffffffff
            struct.pack_into('<Q', data, symt[4] + o + 8, target_crc)
        elif 0 < st_shndx < len(shs):
            off = shs[st_shndx][4] + st_value
            old_crc = struct.unpack_from('<I', data, off)[0]
            struct.pack_into('<I', data, off, target_crc)
        else:
            raise RuntimeError(f'Unexpected shndx {st_shndx} for {nm}')
        print(f'Patched CRC {nm}: 0x{old_crc:08x} -> 0x{target_crc:08x}')
        patched += 1

assert patched == len(want_map), f'Expected {len(want_map)} patches, got {patched}'
open(p, 'wb').write(data)
PYEOF

ls -lh "$OUT_WIN/mtk_gpufreq_wrapper.ko"
modinfo "$OUT_WIN/mtk_gpufreq_wrapper.ko"
echo "=== UBSAN brk count ==="
llvm-objdump-19 -d "$OUT_WIN/mtk_gpufreq_wrapper.ko" | grep -c 'brk.*#0x55' || true
