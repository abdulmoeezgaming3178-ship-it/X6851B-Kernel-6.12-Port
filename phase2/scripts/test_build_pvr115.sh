#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"

BUILD="/root/build_pvr_115"
rm -rf "$BUILD"
mkdir -p "$BUILD"
cp -r /root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109 "$BUILD/pvr"

# Create standalone Kbuild for MT6855 volcanic -> pvrsrvkm.ko
cat > "$BUILD/pvr/Kbuild" << 'EOF'
PVR_ARCH := volcanic
MTK_PLATFORM := mt6855
CONFIG_MTK_GPU_SUPPORT := m
LOCAL_MTK_GPU_PROTECTED_SUPPORT := n
CONFIG_SYNC_FILE := y
CONFIG_EVENT_TRACING := y
RGX_TOP := $(src)
MTK_HDR := /root/gpu_src/mtk_gpu_hdrs

# Disable UBSAN traps under GKI CONFIG_UBSAN_TRAP for legacy 1.15 structs
UBSAN_SANITIZE := n

ccflags-y += -include $(RGX_TOP)/include/config_kernel_user_mt6855.h
ccflags-y += -D__linux__ -O2 -fno-strict-aliasing -Wno-error
ccflags-y += -Wno-missing-field-initializers -Wno-format-zero-length -Wno-unused-parameter -Wno-sign-compare -Wno-type-limits
ccflags-y += -Wno-unused-function -Wno-unused-variable -Wno-missing-prototypes -Wno-strict-prototypes -Wno-declaration-after-statement
ccflags-y += \
	-I$(MTK_HDR)/drivers/gpu/mediatek \
	-I$(MTK_HDR)/drivers/gpu/mediatek/ged/include \
	-I$(MTK_HDR)/drivers/gpu/mediatek/mt-plat \
	-I$(MTK_HDR)/drivers/gpu/mediatek/gpufreq \
	-I$(MTK_HDR)/drivers/gpu/mediatek/gpufreq/v2/include \
	-I$(MTK_HDR)/drivers/gpu/mediatek/gpu_bm \
	-I$(MTK_HDR)/drivers/gpu/mediatek/gpueb/include \
	-I$(MTK_HDR)/drivers/gpu/mediatek/hal \
	-I$(MTK_HDR)/drivers/misc/mediatek/include \
	-I$(MTK_HDR)/drivers/misc/mediatek/include/mt-plat \
	-I$(MTK_HDR)/drivers/misc/mediatek/aee/aed

include $(src)/Makefile

# Rename output target to pvrsrvkm.ko (matching vendor_dlkm modules.load!)
obj-m := pvrsrvkm.o
EOF

# Remove conflicting final obj- line in Makefile so Kbuild controls obj-m := pvrsrvkm.o
sed -i '/ifeq (\$(LOCAL_MTK_GPU_PROTECTED_SUPPORT),y)/,$d' "$BUILD/pvr/Makefile"

make -C /root/gki612 M="$BUILD/pvr" ARCH=arm64 LLVM=1 LLVM_IAS=1 -k -j"$(nproc)" modules 2>&1 | tee /tmp/pvr_build_pass1.log || true
echo "=== ERROR SUMMARY (unique error files & count) ==="
grep "error:" /tmp/pvr_build_pass1.log | sed 's/:[0-9]*:[0-9]*:.*//' | sort | uniq -c | sort -nr | head -n 30
echo "=== FIRST 60 ERROR LINES ==="
grep -n "error:" /tmp/pvr_build_pass1.log | head -n 60
