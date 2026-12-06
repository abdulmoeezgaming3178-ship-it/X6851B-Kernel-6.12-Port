#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:$PATH"

SRC="/root/gpu_src/m115_rtm/gpu_rgx/m1.15RTM26133109"
BUILD="/root/build_pvr_115"
RTM="$BUILD/pvr"
MTK_HDR="/root/gpu_src/mtk_gpu_hdrs"
RAMA_GF="/root/gpu_src/rama_gpufreq"
OUT_WIN="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/out"

rm -rf "$BUILD"
mkdir -p "$BUILD" "$OUT_WIN"
cp -r "$SRC" "$RTM"

cd "$RTM"

# 1. Global C99/Linux 6.12 header & string cleanups
sed -i 's/-Wdeclaration-after-statement/-Wno-declaration-after-statement/g' Makefile
sed -i '/ifeq (\$(LOCAL_MTK_GPU_PROTECTED_SUPPORT),y)/,$d' Makefile
# Remove pvr_ion_stats.o from Makefile (ION removed in 6.12; A15 stock uses dma_buf)
sed -i '/pvr_ion_stats\.o/d' Makefile
grep -rl '#include <stdarg.h>' . | xargs -r sed -i 's|#include <stdarg.h>|#include <linux/stdarg.h>|g'
grep -rl '#include <stdbool.h>' . | xargs -r sed -i 's|#include <stdbool.h>|#include <linux/types.h>|g'
grep -rl '\bstrlcpy\b' . | xargs -r sed -i 's/\bstrlcpy\b/strscpy/g'

# 2. Disable legacy ION headers in config_kernel_user_mt6855.h (keep DMABUF!)
sed -i 's|^#define SUPPORT_ION$|/* #undef SUPPORT_ION */|' include/config_kernel_user_mt6855.h
sed -i 's|^#define PVRSRV_ENABLE_PVR_ION_STATS$|/* #undef PVRSRV_ENABLE_PVR_ION_STATS */|' include/config_kernel_user_mt6855.h

# 3. pvr_procfs.c: PDE_DATA -> pde_data (Linux 5.17+)
sed -i 's/\bPDE_DATA(/pde_data(/g' services/server/env/linux/pvr_procfs.c

# 4. pvr_debug.c: task_tgid_nr(current) -> current->tgid
sed -i 's/task_tgid_nr(current)/current->tgid/g' services/server/env/linux/pvr_debug.c

# 5. pvr_drm.c: remove obsolete DRM_UNLOCKED (Linux 6.8+), add FOP_UNSIGNED_OFFSET (Linux 6.12 mandatory in drm_open_helper), and import DMA_BUF namespace
sed -i 's/ | DRM_UNLOCKED//g' services/server/env/linux/pvr_drm.c
sed -i 's/\.read\t\t\t= drm_read,/\.read\t\t\t= drm_read,\n\t.fop_flags\t\t= FOP_UNSIGNED_OFFSET,/' services/server/env/linux/pvr_drm.c
echo 'MODULE_IMPORT_NS(DMA_BUF);' >> services/server/env/linux/pvr_drm.c

# 6. pvr_platform_drv.c: platform_driver.remove returns void in Linux 6.11+
python3 - << 'PYEOF'
p = 'services/server/env/linux/pvr_platform_drv.c'
s = open(p).read()
old = 'static int pvr_remove(struct platform_device *pdev)'
assert old in s
s = s.replace(old, 'static void pvr_remove(struct platform_device *pdev)', 1)
idx = s.index('static void pvr_remove(')
end = s.index('static void pvr_shutdown(', idx)
body = s[idx:end].replace('\treturn 0;\n', '\treturn;\n')
s = s[:idx] + body + s[end:]
open(p, 'w').write(s)
PYEOF

# 6b. sysconfig.c: Linux 6.0+ DT platform devices must use platform_get_irq() instead of platform_get_resource(IORESOURCE_IRQ)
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

# 7. osfunc.c, pmr_os.c, pvr_fence.h: Linux 6.12 GKI mm/wq/sscanf compatibility
# - vm_flags_set() (Linux 6.3+)
# - remap_pfn_range() instead of unexported vmf_insert_mixed()
# - flush_workqueue(system_wq) instead of deprecated flush_scheduled_work()
# - sscanf() dispatcher instead of unexported vsscanf()
sed -i 's/flush_scheduled_work();/__flush_workqueue(system_wq);/g' services/server/env/linux/pvr_fence.h
sed -i 's/ps_vma->vm_flags |= \([^;]*\);/vm_flags_set(ps_vma, \1);/g' services/server/env/linux/pmr_os.c

python3 - << 'PYEOF'
# 7a. osfunc.c
p = 'services/server/env/linux/osfunc.c'
s = open(p).read()

old_vsscanf = '''\tva_start(argList, pszFormat);
\tiCount = vsscanf(pStr, pszFormat, argList);
\tva_end(argList);'''
new_vsscanf = '''\t{
\t\tvoid *a[6] = {NULL};
\t\tint n = 0;
\t\tconst char *q = pszFormat;
\t\twhile (*q && n < 6) {
\t\t\tif (*q == '%') {
\t\t\t\tq++;
\t\t\t\tif (*q && *q != '%')
\t\t\t\t\tn++;
\t\t\t}
\t\t\tif (*q)
\t\t\t\tq++;
\t\t}
\t\tva_start(argList, pszFormat);
\t\tfor (int i = 0; i < n; i++)
\t\t\ta[i] = va_arg(argList, void *);
\t\tva_end(argList);
\t\tswitch (n) {
\t\tcase 1: iCount = sscanf(pStr, pszFormat, a[0]); break;
\t\tcase 2: iCount = sscanf(pStr, pszFormat, a[0], a[1]); break;
\t\tcase 3: iCount = sscanf(pStr, pszFormat, a[0], a[1], a[2]); break;
\t\tcase 4: iCount = sscanf(pStr, pszFormat, a[0], a[1], a[2], a[3]); break;
\t\tcase 5: iCount = sscanf(pStr, pszFormat, a[0], a[1], a[2], a[3], a[4]); break;
\t\tcase 6: iCount = sscanf(pStr, pszFormat, a[0], a[1], a[2], a[3], a[4], a[5]); break;
\t\tdefault: iCount = 0; break;
\t\t}
\t}'''
assert old_vsscanf in s, 'vsscanf block not found in osfunc.c'
s = s.replace(old_vsscanf, new_vsscanf, 1)

s = s.replace('psVMA->vm_flags |= VM_MIXEDMAP;', 'vm_flags_clear(psVMA, VM_MIXEDMAP); vm_flags_set(psVMA, VM_PFNMAP);')
s = s.replace('(psVMA->vm_flags & VM_MIXEDMAP)', '(psVMA->vm_flags & (VM_MIXEDMAP | VM_PFNMAP))')

old_vmf = '''\t\t\t\tvm_fault_t vmf;

\t\t\t\tvmf = vmf_insert_mixed(psVMA, uiCPUVirtAddr, sPFN);
\t\t\t\tif (vmf & VM_FAULT_ERROR)
\t\t\t\t{
\t\t\t\t\terr = vm_fault_to_errno(vmf, 0);
\t\t\t\t}
\t\t\t\telse
\t\t\t\t{
\t\t\t\t\terr = 0;
\t\t\t\t}'''
new_vmf = '''\t\t\t\terr = remap_pfn_range(psVMA, uiCPUVirtAddr, pfn_t_to_pfn(sPFN), ui32PageSize, psVMA->vm_page_prot);'''
assert old_vmf in s, 'vmf_insert_mixed block not found in osfunc.c'
s = s.replace(old_vmf, new_vmf, 1)
open(p, 'w').write(s)

# 7b. pmr_os.c
p = 'services/server/env/linux/pmr_os.c'
s = open(p).read()
old_pmr_vmf = '''\t\t\tvm_fault_t vmf;

\t\t\tvmf = vmf_insert_mixed(ps_vma,
\t\t\t\t\t\t\t\t\tps_vma->vm_start + uiOffset,
\t\t\t\t\t\t\t\t\tsPFN);
\t\t\tif (vmf & VM_FAULT_ERROR)
\t\t\t{
\t\t\t\tiStatus = vm_fault_to_errno(vmf, 0);
\t\t\t}
\t\t\telse
\t\t\t{
\t\t\t\tiStatus = 0;
\t\t\t}'''
new_pmr_vmf = '''\t\t\tiStatus = remap_pfn_range(ps_vma, ps_vma->vm_start + uiOffset, pfn_t_to_pfn(sPFN), 1ULL << uiLog2PageSize, ps_vma->vm_page_prot);'''
assert old_pmr_vmf in s, 'vmf_insert_mixed block not found in pmr_os.c'
s = s.replace(old_pmr_vmf, new_pmr_vmf, 1)

old_pmr_flag = '''\t\tif (bUseMixedMap)
\t\t{
\t\t\tvm_flags_set(ps_vma, VM_MIXEDMAP);
\t\t}'''
new_pmr_flag = '''\t\tif (bUseMixedMap)
\t\t{
\t\t\tbUseVMInsertPage = IMG_FALSE;
\t\t\tvm_flags_set(ps_vma, VM_PFNMAP);
\t\t}'''
assert old_pmr_flag in s, 'bUseMixedMap flag block not found in pmr_os.c'
s = s.replace(old_pmr_flag, new_pmr_flag, 1)
open(p, 'w').write(s)
PYEOF

# 8. physmem_dmabuf.c: struct dma_buf_map -> struct iosys_map + _unlocked variants (Linux 6.2+)
python3 - << 'PYEOF'
p = 'services/server/env/linux/physmem_dmabuf.c'
s = open(p).read()
s = s.replace('#include <linux/dma-buf.h>', '#include <linux/dma-buf.h>\n#include <linux/iosys-map.h>')
s = s.replace('struct dma_buf_map', 'struct iosys_map')
s = s.replace('dma_buf_vmap(', 'dma_buf_vmap_unlocked(')
s = s.replace('dma_buf_vunmap(', 'dma_buf_vunmap_unlocked(')
s = s.replace('dma_buf_map_attachment(', 'dma_buf_map_attachment_unlocked(')
s = s.replace('dma_buf_unmap_attachment(', 'dma_buf_unmap_attachment_unlocked(')
open(p, 'w').write(s)
PYEOF

# 9. physmem_osmem_linux.c: shrinker_alloc / shrinker_register / shrinker_free (Linux 6.7+)
python3 - << 'PYEOF'
p = 'services/server/env/linux/physmem_osmem_linux.c'
s = open(p).read()
old_def = '''static struct shrinker g_sShrinker =
{
\t.count_objects = _CountObjectsInPagePool,
\t.scan_objects = _ScanObjectsInPagePool,
\t.seeks = DEFAULT_SEEKS
};'''
new_def = '''static struct shrinker *g_psShrinker;'''
assert old_def in s, 'g_sShrinker def not found'
s = s.replace(old_def, new_def, 1)

old_reg = 'register_shrinker(&g_sShrinker);'
new_reg = '''g_psShrinker = shrinker_alloc(0, "pvr-pagepool");
\t\tif (g_psShrinker) {
\t\t\tg_psShrinker->count_objects = _CountObjectsInPagePool;
\t\t\tg_psShrinker->scan_objects = _ScanObjectsInPagePool;
\t\t\tg_psShrinker->seeks = DEFAULT_SEEKS;
\t\t\tshrinker_register(g_psShrinker);
\t\t}'''
assert old_reg in s
s = s.replace(old_reg, new_reg, 1)

old_unreg = 'unregister_shrinker(&g_sShrinker);'
new_unreg = 'if (g_psShrinker) { shrinker_free(g_psShrinker); g_psShrinker = NULL; }'
assert old_unreg in s
s = s.replace(old_unreg, new_unreg, 1)
open(p, 'w').write(s)
PYEOF

# 10. rogue_trace_events.h & pvr_fence_trace.h: Linux 6.10+ 1-arg __assign_str(dst)
python3 - << 'PYEOF'
for p in ['services/server/env/linux/rogue_trace_events.h', 'services/server/env/linux/pvr_fence_trace.h']:
    s = open(p).read()
    macro = '\n#ifndef pvr_assign_str\n#define pvr_assign_str(a, b) __assign_str(a);\n#endif\n'
    s = s.replace('__assign_str(', 'pvr_assign_str(')
    anchor = '#include <linux/tracepoint.h>'
    assert anchor in s, f'{anchor} not found in {p}'
    s = s.replace(anchor, anchor + macro, 1)
    open(p, 'w').write(s)
PYEOF

# 10b. pvr_bridge_k.c: only clear VM_MAYWRITE when !VM_WRITE (mandatory in Linux 6.12 mm/memory.c sanitize_fault_flags)
python3 - << 'PYEOF'
p = 'services/server/env/linux/pvr_bridge_k.c'
s = open(p).read()
old = '\tpvr_vm_flags_clear(ps_vma, VM_MAYWRITE);\n'
new = '''\tif (!BITMASK_HAS(ps_vma->vm_flags, VM_WRITE))
\t{
\t\tpvr_vm_flags_clear(ps_vma, VM_MAYWRITE);
\t}

\tif (!BITMASK_HAS(ps_vma->vm_flags, VM_READ))
\t{
\t\tpvr_vm_flags_clear(ps_vma, VM_MAYREAD);
\t}
'''
assert old in s, 'VM_MAYWRITE line not found in pvr_bridge_k.c'
s = s.replace(old, new, 1)
open(p, 'w').write(s)
PYEOF

# 11. Write Kbuild with CONFIG_MTK_GPUFREQ_V2 + rama gpufreq_v2.h include path
cat > "$RTM/Kbuild" << EOF
PVR_ARCH := volcanic
MTK_PLATFORM := mt6855
CONFIG_MTK_GPU_SUPPORT := m
LOCAL_MTK_GPU_PROTECTED_SUPPORT := n
CONFIG_SYNC_FILE := y
CONFIG_EVENT_TRACING := y
RGX_TOP := \$(src)
UBSAN_SANITIZE := n

ccflags-y += -include \$(RGX_TOP)/include/config_kernel_user_mt6855.h
ccflags-y += -D__linux__ -DCONFIG_MTK_GPUFREQ_V2=1 -DPOWER_OFF=GPU_PWR_OFF -DPOWER_ON=GPU_PWR_ON -O2 -fno-strict-aliasing -Wno-error
ccflags-y += -Wno-missing-field-initializers -Wno-format-zero-length -Wno-unused-parameter -Wno-sign-compare -Wno-type-limits
ccflags-y += -Wno-unused-function -Wno-unused-variable -Wno-missing-prototypes -Wno-strict-prototypes -Wno-declaration-after-statement
ccflags-y += \
	-I$RAMA_GF/include \
	-I$MTK_HDR/include \
	-I$MTK_HDR/drivers/gpu/mediatek \
	-I$MTK_HDR/drivers/gpu/mediatek/ged/include \
	-I$MTK_HDR/drivers/gpu/mediatek/mt-plat \
	-I$MTK_HDR/drivers/gpu/mediatek/gpufreq \
	-I$MTK_HDR/drivers/gpu/mediatek/gpu_bm \
	-I$MTK_HDR/drivers/gpu/mediatek/gpueb/include \
	-I$MTK_HDR/drivers/gpu/mediatek/hal \
	-I$MTK_HDR/drivers/misc/mediatek/include \
	-I$MTK_HDR/drivers/misc/mediatek/include/mt-plat \
	-I$MTK_HDR/drivers/misc/mediatek/aee/aed

include \$(src)/Makefile

obj-m := pvrsrvkm.o
EOF

echo "=== Compiling PowerVR 1.15@6133110 pvrsrvkm.ko against GKI 6.12.38 ==="
make -C /root/gki612 M="$RTM" ARCH=arm64 LLVM=1 LLVM_IAS=1 -j"$(nproc)" modules 2>&1 | tee /root/pvr_pass4.log
ls -lh "$RTM/pvrsrvkm.ko"
cp "$RTM/pvrsrvkm.ko" "$OUT_WIN/pvrsrvkm.debug.ko"
llvm-strip --strip-debug -o "$OUT_WIN/pvrsrvkm.ko" "$RTM/pvrsrvkm.ko"
ls -lh "$OUT_WIN/pvrsrvkm.ko"
modinfo "$OUT_WIN/pvrsrvkm.ko"
echo "=== UBSAN brk count ==="
llvm-objdump-19 -d "$OUT_WIN/pvrsrvkm.ko" | grep -c 'brk.*#0x55' || true
