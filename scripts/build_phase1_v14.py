#!/usr/bin/env python3
"""
Phase 1 v14 Builder — Fixes A12 hwcomposer HRT check_disp_info() gles_head/tail=(0,0) regression in drm_a12_compat.ko!

Exact binary-proven root cause from analysis/hwcomposer.mtk_common.so (DrmHrt::fillDispLayer @ 0xfbd40)
and stock A15 mediatek-drm.ko (0xf3e54) vs stock A16 mediatek_drm_v1.ko (0x14ef0c):
  - DrmHrt::fillDispLayer() zeroes m_disp_layer (168 B), sets hrt_num = -1, and only writes
    gles_head[d] = -1, gles_tail[d] = -1 for active displays (Display 0), leaving inactive
    displays (d = 1, 2, 3) with layer_num = 0, gles_head = 0, gles_tail = 0.
  - A15 (5.10) check_disp_info() checked `(layer_num != 0 && gtail >= layer_num)`, allowing (0,0,0).
  - A16 (6.12) check_disp_info() dropped `layer_num != 0` -> `0 >= 0` rejected EVERY HRT ioctl with
    `[HRT] gles invalid, disp:1, head:0, tail:0`, leaving hrt_num == -1 and crashing setupHwcLayers+460.

v14 normalizes inactive displays (layer_num == 0, ghead >= 0, gtail >= ghead) to (-1, -1) before
calling A16 mtk_layering_rule_ioctl, only copies gles_head/tail back for displays with layer_num > 0,
and exposes 0444 live HRT telemetry counters under /sys/module/drm_a12_compat/parameters/.
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V13_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v13')
V14_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v14')
WORK = os.path.join(V14_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_DRM_COMPAT = os.path.join(BASE, 'phase2', 'out', 'drm_a12_compat.ko')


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


print('=== 1. VERIFYING v14 drm_a12_compat.ko ===')
out_abi = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_DRM_COMPAT])
assert 'this_module size: 1600' in out_abi and '0 missing | 0 mismatch' in out_abi, out_abi
print('[drm_a12_compat.ko] OK (' + out_abi.splitlines()[1].strip() + ')')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v14.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V13_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)

mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
shutil.copy2(NEW_DRM_COMPAT, os.path.join(mod_dir, 'drm_a12_compat.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V13_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V13_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V14_DIR, 'vendor_dlkm_612_v14.img')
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
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v14.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v14',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v13': [
        'Fixed A12 hwcomposer HRT check_disp_info() gles_head=0/gles_tail=0/layer_num=0 rejection on inactive displays (d=1..3) by normalizing to (-1,-1) before calling A16 mtk_layering_rule_ioctl',
        'Preserved untouched gles_head/tail on displays with layer_num <= 0 on ioctl return',
        'Added 0444 live telemetry module_params under /sys/module/drm_a12_compat/parameters/',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'vendor_dlkm_612_v14.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V14_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
