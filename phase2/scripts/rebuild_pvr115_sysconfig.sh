#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"
RTM="/root/build_pvr_115/pvr"
OUT_WIN="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out"

cd "$RTM"
python3 - << 'PYEOF'
p = 'services/system/volcanic/rgx_mtk/sysconfig.c'
s = open(p).read()
old = '''\t/* setup IRQ from dts */
\tirq_res = platform_get_resource(gpsPVRCfgDev, IORESOURCE_IRQ, 0);
\tif (irq_res) {
\t\tgsDevices[0].ui32IRQ = irq_res->start;
\t\tPVR_LOG(("irq_res = 0x%llx", irq_res->start));
\t} else {
\t\tMTK_LOGE("irq_res = NULL");
\t\treturn PVRSRV_ERROR_INIT_FAILURE;
\t}'''
new = '''\t/* setup IRQ from dts (Linux 6.0+ requires platform_get_irq) */
\t{
\t\tint irq_num = platform_get_irq(gpsPVRCfgDev, 0);
\t\t(void)irq_res;
\t\tif (irq_num >= 0) {
\t\t\tgsDevices[0].ui32IRQ = (IMG_UINT32)irq_num;
\t\t\tPVR_LOG(("irq_num = %d", irq_num));
\t\t} else {
\t\t\tMTK_LOGE("platform_get_irq failed: %d", irq_num);
\t\t\treturn PVRSRV_ERROR_INIT_FAILURE;
\t\t}
\t}'''
assert old in s, 'irq_res block not found in sysconfig.c'
s = s.replace(old, new, 1)
open(p, 'w').write(s)
PYEOF

make -C /root/gki612 M="$RTM" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules
cp "$RTM/pvrsrvkm.ko" "$OUT_WIN/pvrsrvkm.debug.ko"
llvm-strip --strip-debug -o "$OUT_WIN/pvrsrvkm.ko" "$RTM/pvrsrvkm.ko"
ls -lh "$OUT_WIN/pvrsrvkm.ko"
echo "=== UBSAN brk count ==="
llvm-objdump-19 -d "$OUT_WIN/pvrsrvkm.ko" | grep -c 'brk.*#0x55' || true
