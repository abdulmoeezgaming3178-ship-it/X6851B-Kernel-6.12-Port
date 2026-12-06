#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Check ALL vcp / vcu / vcodec / smi / slbc exports in stock612 symvers ==="
grep -E "	(vcp_|is_vcp_|get_vcp_|trigger_vcp_|dump_vcp_|vcu_|mtk_vcodec_|mtk_v4l2_|mtk_vdec_|mtk_venc_|slbc_|mtk_smi_|smi_|mtk_icc_|of_mtk_icc_|mtk_iommu_|mtk_dma_sync|v4l_fill_mtk)" "$BASE/phase2/Module.symvers.stock612" | awk '{print $2, $3}' | sort

echo ""
echo "=== 2. Quick ioctl size diff check on camera_isp / camera_dip / imgsensor_isp6s ==="
python3 - <<'PY'
import subprocess, re, os
base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
mods = [
    "camera_mem.ko",
    "camera_isp.ko",
    "camera_dip_isp6s.ko",
    "camera_wpe_isp6s.ko",
    "camera_mfb_isp6s.ko",
    "camera_rsc_isp6s.ko",
    "camera_fdvt_isp51.ko",
    "imgsensor_isp6s.ko",
]
def get_ioctls(ko):
    if not os.path.exists(ko): return set()
    out = subprocess.check_output(["llvm-objdump-19", "-d", ko], text=True)
    regs = {}
    cmds = set()
    for ln in out.splitlines():
        m = re.search(r"mov\s+w(\d+),\s+#0x([0-9a-f]+)", ln)
        if m: regs[m.group(1)] = int(m.group(2), 16)
        m2 = re.search(r"movk\s+w(\d+),\s+#0x([0-9a-f]+),\s+lsl #16", ln)
        if m2:
            r = m2.group(1)
            val = (int(m2.group(2), 16) << 16) | regs.get(r, 0)
            regs[r] = val
            dr = (val >> 30) & 3
            sz = (val >> 16) & 0x3fff
            typ = (val >> 8) & 0xff
            nr = val & 0xff
            if dr in (1,2,3) and 4 <= sz <= 0x800 and 0x20 <= typ <= 0x7e and nr < 0x80:
                cmds.add((typ, nr, dr, sz, val))
    return cmds

for m in mods:
    p15 = f"{base}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/{m}"
    p16 = f"{base}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/{m}"
    c15 = get_ioctls(p15)
    c16 = get_ioctls(p16)
    by15 = {(t,n): (d,s,v) for (t,n,d,s,v) in c15}
    by16 = {(t,n): (d,s,v) for (t,n,d,s,v) in c16}
    diffs = []
    for k in sorted(set(by15) & set(by16)):
        if by15[k][1] != by16[k][1] or by15[k][0] != by16[k][0]:
            diffs.append((k, by15[k], by16[k]))
    print(f"{m:24s}: A15={len(by15):3d} A16={len(by16):3d} size/dir_diffs={len(diffs)}")
    for (t,n), a, b in diffs[:15]:
        print(f"   type='{chr(t)}' nr=0x{n:02x}: A15=0x{a[2]:08x}(sz=0x{a[1]:x}) vs A16=0x{b[2]:08x}(sz=0x{b[1]:x})")
PY
