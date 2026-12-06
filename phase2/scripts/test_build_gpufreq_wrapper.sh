#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"

BUILD="/root/build_gpufreq_wrapper"
MTK="/root/gpu_src/mtk_gpu_hdrs"
rm -rf "$BUILD"
mkdir -p "$BUILD"
cp -r "$MTK/drivers/gpu/mediatek/gpufreq/v2/"* "$BUILD/"

# Create clean Kbuild for mtk_gpufreq_wrapper.ko (gpufreq_v2.c + gpufreq_history.c + gpufreq_debug.c)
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

# Remove Kbuild conflict with Makefile
rm -f "$BUILD/Makefile"

make -C /root/gki612 M="$BUILD" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules 2>&1 | tee /tmp/gf_build.log || true
ls -lh "$BUILD/mtk_gpufreq_wrapper.ko" 2>/dev/null || true
