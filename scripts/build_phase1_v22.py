#!/usr/bin/env python3
"""
Phase 1 v22 Builder — Complete 100% Daily-Driver vendor_dlkm_612_v22.img

Changes vs v21:
1. mtk-vcodec-enc.ko & mtk-vcodec-dec.ko:
   - Import shared `extern struct vcu_v4l2_func vcu_func` from stock mtk-vcodec-common.ko
     (instead of a private zeroed copy in .bss).
   - Match stock A16 (6.12) mtk-vcu.ko ABI in compat_612/mtk_vcu.h:
     * 4-pointer struct vcu_v4l2_callback_func (enc_prepare, enc_unprepare,
       gce_timeout_dump, vdec_realease_lock) with exact KCFI typeids.
     * 14-pointer struct vcu_v4l2_func (0x70 B, removes legacy vcu_{get,put}_gce_lock).
   - Match MT6855 stock A15 & A16 architecture (mediatek,vcp-support = <1>):
     * VDEC runs on VCP (mtk_vcodec_vcp bit 0 = 1).
     * VENC runs on VCU/v3avpud + 2 GCE threads (mtk_vcodec_vcp bit 1 = 0 when
       mtk-vcu.ko is loaded), restoring mediatek,uniq_dom/uniq-dom = <1> so
       all VENC buffers allocate in 32-bit dom[1] (< 4 GB) matching MT6855's
       28-bit (addr[31:4]) VENC hardware registers.
"""
import os
import struct
import shutil
import subprocess
import hashlib
import json
import datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V21_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v21')
V22_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v22')
WORK = os.path.join(V22_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_DRM_COMPAT = os.path.join(BASE, 'phase2', 'out', 'drm_a12_compat.ko')
NEW_VDEC = os.path.join(BASE, 'phase2', 'sources', 'mtk_vcodec_v1', 'mtk-vcodec-dec.ko')
NEW_VENC = os.path.join(BASE, 'phase2', 'sources', 'mtk_vcodec_v1', 'mtk-vcodec-enc.ko')

VENDOR_DLKM_MAX_BYTES = 26669056


def run_checked(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'Failed ({p.returncode}): {cmd}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p.stdout + '\n' + p.stderr


def to_wsl_path(win_path):
    p = os.path.abspath(win_path)
    drive = p[0].lower()
    return f'/mnt/{drive}/' + p[3:].replace('\\', '/')


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def check_ubsan_traps(ko_path):
    wsl_ko = to_wsl_path(ko_path)
    out = run_checked([
        'wsl', '-d', 'Ubuntu-24.04', '-u', 'root', 'python3', '-c',
        f"import subprocess; "
        f"s = subprocess.check_output(['llvm-objdump-19', '-d', '{wsl_ko}'], text=True); "
        f"cnt = sum(1 for l in s.splitlines() if 'brk' in l and '#0x55' in l); "
        f"print(cnt)"
    ]).strip()
    cnt = int(out.splitlines()[-1].strip())
    assert cnt == 0, f'{os.path.basename(ko_path)} has {cnt} UBSAN brk #0x55 traps!'
    return cnt


print('=== 1. VERIFYING v22 KERNEL MODULES ===')
for label, path in [
    ('drm_a12_compat.ko', NEW_DRM_COMPAT),
    ('mtk-vcodec-dec.ko', NEW_VDEC),
    ('mtk-vcodec-enc.ko', NEW_VENC),
]:
    out_abi = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), path])
    assert 'this_module size: 1600' in out_abi, f'{label} bad this_module size:\n{out_abi}'
    assert '0 missing | 0 mismatch' in out_abi, f'{label} ABI import error:\n{out_abi}'
    ubsan_cnt = check_ubsan_traps(path)
    imp_line = [l.strip() for l in out_abi.splitlines() if l.strip().startswith('Imports:')][0]
    print(f'  [OK] {label:20s} ({os.path.getsize(path):>7,} B) | {imp_line} | UBSAN brk={ubsan_cnt}')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v22.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V21_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)

mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
shutil.copy2(NEW_DRM_COMPAT, os.path.join(mod_dir, 'drm_a12_compat.ko'))
shutil.copy2(NEW_VDEC, os.path.join(mod_dir, 'mtk-vcodec-dec.ko'))
shutil.copy2(NEW_VENC, os.path.join(mod_dir, 'mtk-vcodec-enc.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V21_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V21_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V22_DIR, 'vendor_dlkm_612_v22.img')
if os.path.exists(dlkm_out):
    os.remove(dlkm_out)
out = run_checked([
    MKFS_EROFS, '-zlz4hc,9', '-T', '1230768000',
    '--mount-point=/vendor_dlkm',
    f'--fs-config-file={fs_cfg_path}',
    f'--file-contexts={fc_path}',
    dlkm_out, dlkm_stage,
])
print(out.strip().splitlines()[-8:])

dlkm_sz = os.path.getsize(dlkm_out)
headroom = VENDOR_DLKM_MAX_BYTES - dlkm_sz
print(f'  vendor_dlkm_612_v22.img size: {dlkm_sz:,} B / {VENDOR_DLKM_MAX_BYTES:,} B (headroom: {headroom:,} B)')
assert dlkm_sz <= VENDOR_DLKM_MAX_BYTES, f'Exceeds max size: {dlkm_sz}'

sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])
print('  [VERIFIED] EROFS superblock & extract.erofs -p integrity check PASSED!')

manifest = {
    'build': 'phase1_stock612_v22',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'unchanged_partitions': {
        'boot_a': 'builds/phase1_stock612_v18/boot_612_v18_ksun.img',
        'vendor_boot_a': 'builds/phase1_stock612_v17/vendor_boot_612_v17.img',
        'dtbo_a': 'builds/phase1_stock612_v18/dtbo_612_v18.img',
    },
    'changes_vs_v21': [
        'mtk-vcodec-enc.ko & mtk-vcodec-dec.ko: import shared extern vcu_func from stock mtk-vcodec-common.ko instead of private zeroed copy',
        'mtk-vcodec-enc.ko & mtk-vcodec-dec.ko: align struct vcu_v4l2_callback_func (4 ptrs) and struct vcu_v4l2_func (14 ptrs, 0x70 B) to stock A16 (6.12) mtk-vcu.ko ABI with verified KCFI typeids',
        'mtk-vcodec-enc.ko: run MT6855 hardware encoder on VCU (v3avpud + 2 GCE threads, mtk_vcodec_vcp=1) with unique_domain=1 (32-bit dom[1] < 4 GB) matching stock A15/A16 MT6855 architecture',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'mtk-vcodec-dec.ko': {'size': os.path.getsize(NEW_VDEC), 'sha256': sha256_file(NEW_VDEC)},
        'mtk-vcodec-enc.ko': {'size': os.path.getsize(NEW_VENC), 'sha256': sha256_file(NEW_VENC)},
        'vendor_dlkm_612_v22.img': {
            'size': dlkm_sz,
            'max_bytes': VENDOR_DLKM_MAX_BYTES,
            'headroom_bytes': headroom,
            'sha256': sha256_file(dlkm_out),
        },
    },
}
open(os.path.join(V22_DIR, 'manifest.json'), 'w', encoding='utf-8').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
