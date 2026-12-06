#!/usr/bin/env python3
"""
Phase 1 v10 Builder — Adds Linux 6.12 mandatory `.fop_flags = FOP_UNSIGNED_OFFSET` to `pvr_drm_fops`!

In v9, `mtk_gpufreq_wrapper` (A15 GPUEB bridge), `mtk_gpufreq_mt6855`, `ged`, and `pvrsrvkm` (`1.15@6133110`)
ALL probed cleanly, creating `/dev/dri/card1`, `/dev/dri/renderD128`, `/dev/pvr_sync`, and all 5 `pvr_*` kthreads,
with ZERO kernel crashes and live Android ADB!
However, `open("/dev/dri/renderD128", O_RDWR)` returned `-EINVAL` inside Linux 6.12 `drm_open_helper()`:
    if (WARN_ON_ONCE(!(filp->f_op->fop_flags & FOP_UNSIGNED_OFFSET)))
        return -EINVAL;
Adding `.fop_flags = FOP_UNSIGNED_OFFSET` to `pvr_drm_fops` fixes `open("/dev/dri/renderD128")`!
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V9_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v9')
V10_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v10')
WORK = os.path.join(V10_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_PVR = os.path.join(BASE, 'phase2', 'out', 'pvrsrvkm.ko')


def run_checked(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'Command failed ({p.returncode}): {cmd}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p.stdout + '\n' + p.stderr


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


print('=== 1. VERIFYING v10 pvrsrvkm.ko ===')
out_pvr = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_PVR])
assert 'this_module size: 1600' in out_pvr and '0 missing | 0 mismatch' in out_pvr
print('[pvrsrvkm.ko] OK (' + out_pvr.splitlines()[1].strip() + ')')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v10.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V9_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)
shutil.copy2(NEW_PVR, os.path.join(dlkm_stage, 'lib', 'modules', 'pvrsrvkm.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V9_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V9_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V10_DIR, 'vendor_dlkm_612_v10.img')
if os.path.exists(dlkm_out):
    os.remove(dlkm_out)
out = run_checked([
    MKFS_EROFS, '-zlz4hc,9', '-T', '1230768000',
    '--mount-point=/vendor_dlkm',
    f'--fs-config-file={fs_cfg_path}',
    f'--file-contexts={fc_path}',
    dlkm_out, dlkm_stage,
])
print(out.strip())
dlkm_sz = os.path.getsize(dlkm_out)
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v10.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v10',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v9': [
        'pvrsrvkm.ko pvr_drm.c: added .fop_flags = FOP_UNSIGNED_OFFSET to pvr_drm_fops (mandatory in Linux 6.12 drm_open_helper)',
    ],
    'files': {
        'vendor_dlkm_612_v10.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V10_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
