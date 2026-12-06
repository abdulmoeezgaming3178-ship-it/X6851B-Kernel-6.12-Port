#!/bin/bash
A15_SH=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko
A16_SH=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/sensorhub.ko

echo "=== A15 sensorhub timesync symbols ==="
llvm-nm "$A15_SH" | grep -i timesync
echo "=== A16 sensorhub timesync symbols ==="
llvm-nm "$A16_SH" | grep -i timesync

echo "=== A15 timesync_sync_work / send disasm ==="
llvm-objdump -dr "$A15_SH" | awk '/<.*timesync.*>:/,/^$/' | head -n 120
echo "=== A16 timesync_sync_work / send disasm ==="
llvm-objdump -dr "$A16_SH" | awk '/<.*timesync.*>:/,/^$/' | head -n 120

echo "=== Also check A15 vs A16 sensorhub.ko in /root/vcodec_src and /root/gpu_src ==="
find /root/vcodec_src/a15_vcodec /root/gpu_src/mtk_gpu_hdrs -name '*timesync*' 2>/dev/null
