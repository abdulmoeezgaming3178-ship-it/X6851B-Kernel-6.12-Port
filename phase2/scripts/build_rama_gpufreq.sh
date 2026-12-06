#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"

mkdir -p /root/gpu_src/rama_gpufreq/include
BASE="https://raw.githubusercontent.com/ramabondanp/alps-kernel_device_modules/x6871-android16-6.12/drivers/gpu/mediatek/gpufreq/v2"
for f in gpufreq_v2.c gpufreq_history.c gpufreq_debug.c \
         include/gpufreq_v2.h include/gpufreq_common.h include/gpufreq_debug.h \
         include/gpufreq_history.h include/gpufreq_history_common.h include/gpufreq_ipi.h \
         include/gpuppm.h include/gpufreq_mssv.h; do
    curl -sfL "$BASE/$f" -o "/root/gpu_src/rama_gpufreq/$f"
done

# Build baseline from rama_gpufreq
BUILD="/root/build_gpufreq_rama"
rm -rf "$BUILD"
mkdir -p "$BUILD"
cp -r /root/gpu_src/rama_gpufreq/* "$BUILD/"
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

make -C /root/gki612 M="$BUILD" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules
cp "$BUILD/mtk_gpufreq_wrapper.ko" /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out/mtk_gpufreq_wrapper.rama.ko
