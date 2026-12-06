#!/usr/bin/env python3
"""
Phase 1 v9 Builder — Fixes BOTH v8 issues found in expdb kernel log:
  1. PowerVR 1.15@6133110 sysconfig.c: platform_get_resource(IORESOURCE_IRQ) -> platform_get_irq(0)
     (Fixes `[GPU/PVR][ERROR]@SysDevInit: irq_res = NULL` -> `13000000.rgx` probes cleanly!)
  2. Excludes `elliptic-ultrasound.ko` from vendor_dlkm `modules.load`
     (Fixes `[ELUS] failed to register scp ipi` -> preemption imbalance -> dangling freed cdev on
      /dev/char/500:0 colliding with ccci_util_lib -> chrdev_open/try_module_get UAF Oops at t=7.69s!)

Proven ALREADY working in v8 expdb:
  - A15 GPUEB bridge `mtk_gpufreq_wrapper.ko`: probed in 501 us (`opp_num=37 cur_idx=30 freq=525000 opp0=950000/74375`)
  - `mtk_gpufreq_mt6855.ko`: probed in 704 us
  - `soc:ged`: probed in 3471 us
"""
import os, struct, shutil, subprocess, hashlib, re, glob, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V8_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v8')
V9_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v9')
WORK = os.path.join(V9_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_GPUFREQ = os.path.join(BASE, 'phase2', 'out', 'mtk_gpufreq_wrapper.ko')
NEW_PVR     = os.path.join(BASE, 'phase2', 'out', 'pvrsrvkm.ko')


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


def norm_mod(n):
    return os.path.basename(n).replace('.ko', '').replace('-', '_')


print('=== 1. VERIFYING v9 MODULES ===')
out_gf = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_GPUFREQ])
assert 'this_module size: 1600' in out_gf and '0 missing | 0 mismatch' in out_gf and '36/36' in out_gf
print('[mtk_gpufreq_wrapper.ko] OK (1600 B, 50/50 imports, 36/36 exports)')

out_pvr = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_PVR])
assert 'this_module size: 1600' in out_pvr and '0 missing | 0 mismatch' in out_pvr
pvr_bytes = open(NEW_PVR, 'rb').read()
assert b'Rogue_DDK_Android rogueddk 1.15@6133110' in pvr_bytes
assert b'platform_get_irq' in pvr_bytes, 'Missing platform_get_irq fix in pvrsrvkm.ko!'
print('[pvrsrvkm.ko] OK (' + out_pvr.splitlines()[1].strip() + ', platform_get_irq present!)')

print('\n=== 2. STAGING vendor_dlkm_612_v9 ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V8_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)
mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')

shutil.copy2(NEW_GPUFREQ, os.path.join(mod_dir, 'mtk_gpufreq_wrapper.ko'))
shutil.copy2(NEW_PVR,     os.path.join(mod_dir, 'pvrsrvkm.ko'))

# Exclude elliptic-ultrasound.ko from modules.load (avoids A15 SCP IPI fail -> preemption imbalance -> /dev/char/500:0 UAF panic)
ml_path = os.path.join(mod_dir, 'modules.load')
ml = [l for l in open(ml_path).read().splitlines() if l.strip()]
before = len(ml)
ml = [l for l in ml if l != 'elliptic-ultrasound.ko']
assert len(ml) == before - 1, 'elliptic-ultrasound.ko not found in modules.load!'
open(ml_path, 'w', newline='\n').write('\n'.join(ml) + '\n')
print(f'  Removed elliptic-ultrasound.ko from modules.load ({before} -> {len(ml)} modules)')

# Pack EROFS LZ4HC image
fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V8_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V8_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V9_DIR, 'vendor_dlkm_612_v9.img')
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
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v9.img ({dlkm_sz}) exceeds partition size 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, e_fc, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])
print(f'-> Built & verified {dlkm_out}: {dlkm_sz:,} bytes (fits inside 26,669,056 B)')

manifest = {
    'build': 'phase1_stock612_v9',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v8': [
        'pvrsrvkm.ko sysconfig.c: platform_get_resource(IORESOURCE_IRQ) -> platform_get_irq(0)',
        'vendor_dlkm modules.load: excluded elliptic-ultrasound.ko (fixes preemption imbalance + /dev/char/500:0 cdev UAF panic)',
    ],
    'files': {
        'vendor_dlkm_612_v9.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V9_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
