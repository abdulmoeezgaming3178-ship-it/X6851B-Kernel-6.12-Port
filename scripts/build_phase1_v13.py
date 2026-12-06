#!/usr/bin/env python3
"""
Phase 1 v13 Builder — Adds drm_a12_compat.ko to vendor_dlkm (bridges A12 hwcomposer <-> A16 mediatek_drm_v1.ko)!

In v12, GED BridgeID(100) GE_ALLOC succeeded, GraphicBuffers allocated, PowerVR BXM-8-256
rendered full 1080x2436 BootAnimation frames via SkiaGLRenderEngine with ZERO GPU crashes,
and SurfaceFlinger called HWCMediator::displayPresent().
Then A12 hwcomposer.mtk_common.so failed with:
  1. [DRMDEV] property[SKIP_CONFIG] / [PLANE_PROP_PLANE_ALPHA] / [PLANE_PROP_ALPHA_CON] not initialized
  2. [HRT] run: an error when hrt calculating! -> SIGSEGV in setupHwcLayers+460
     because A12 hwcomposer sends 168-byte drm_mtk_layering_info + 60-byte drm_mtk_layer_config,
     while stock A16 mediatek_drm_v1.ko expects 384-byte + 72-byte + 360-byte mml_cfg per layer.

drm_a12_compat.ko (29 KB) loads at the top of vendor_dlkm/lib/modules/modules.load, hooks card0
without touching stock mediatek_drm_v1.ko (keeping 100% of Transsion panel/AOD/CWB/120Hz support):
  - Wraps ioctl 0x45 (DRM_IOCTL_MTK_LAYERING_RULE) with full A15 <-> A16 translation
  - Attaches SKIP_CONFIG (CRTC) and PLANE_PROP_PLANE_ALPHA / PLANE_PROP_ALPHA_CON (planes)
  - Maps PLANE_PROP_PLANE_ALPHA + PLANE_PROP_ALPHA_CON directly to A16 OVL alpha & pixel_blend_mode
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V12_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v12')
V13_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v13')
WORK = os.path.join(V13_DIR, '_work')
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


print('=== 1. VERIFYING drm_a12_compat.ko ===')
out_abi = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_DRM_COMPAT])
assert 'this_module size: 1600' in out_abi and '0 missing | 0 mismatch' in out_abi, out_abi
print('[drm_a12_compat.ko] OK (' + out_abi.splitlines()[1].strip() + ')')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v13.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V12_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)

mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
shutil.copy2(NEW_DRM_COMPAT, os.path.join(mod_dir, 'drm_a12_compat.ko'))

# Add drm_a12_compat.ko at the very top of modules.load (before other dlkm modules / HWC)
ml_path = os.path.join(mod_dir, 'modules.load')
ml_lines = [l for l in open(ml_path, 'r', newline='\n').read().splitlines() if l.strip() != 'drm_a12_compat.ko']
ml_lines.insert(0, 'drm_a12_compat.ko')
open(ml_path, 'w', newline='\n').write('\n'.join(ml_lines) + '\n')

# Add drm_a12_compat.ko to modules.dep
dep_path = os.path.join(mod_dir, 'modules.dep')
dep_lines = [l for l in open(dep_path, 'r', newline='\n').read().splitlines() if not l.startswith('/vendor_dlkm/lib/modules/drm_a12_compat.ko:')]
dep_lines.append('/vendor_dlkm/lib/modules/drm_a12_compat.ko:')
dep_lines.sort()
open(dep_path, 'w', newline='\n').write('\n'.join(dep_lines) + '\n')

# Update fs_config (both stage/etc/fs_config_files and mkfs.erofs fs_config)
fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
fs_lines = [l for l in open(os.path.join(V12_DIR, '_work', 'vendor_dlkm_fs_config'), 'r').read().splitlines()
            if not l.startswith('vendor_dlkm/lib/modules/drm_a12_compat.ko ')]
fs_lines.append('vendor_dlkm/lib/modules/drm_a12_compat.ko 0 0 0644')
open(fs_cfg_path, 'w', newline='\n').write('\n'.join(fs_lines) + '\n')
shutil.copy2(os.path.join(V12_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V13_DIR, 'vendor_dlkm_612_v13.img')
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
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v13.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v13',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v12': [
        'Added drm_a12_compat.ko at top of vendor_dlkm/lib/modules/modules.load: translates A12 hwcomposer 168B/60B DRM_IOCTL_MTK_LAYERING_RULE (0x45) <-> A16 384B/72B/360B, and attaches/handles SKIP_CONFIG (CRTC) + PLANE_PROP_PLANE_ALPHA & PLANE_PROP_ALPHA_CON (planes -> OVL alpha & pixel_blend_mode)',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'vendor_dlkm_612_v13.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V13_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
