#!/usr/bin/env python3
"""
Phase 1 v23 Builder — Production 100% Clean vendor_dlkm_612_v23.img

Changes vs v22:
1. mtk-vcodec-enc.ko:
   - Replace legacy `enc_sem[core_id].count != 0` guard in venc_encode_unprepare()
     with a device-level mutex (`dev->enc_prepare_mutex`) and per-core refcount
     (`dev->enc_hw_refcnt[MTK_VENC_HW_NUM]`), matching stock A16 (6.12)
     mtk-vcodec-enc.ko so VCU GCE prepare/unprepare calls properly balance
     enable_irq()/disable_irq() and VENC clocks/SMI LARB7 power without
     `Unbalanced enable for IRQ 449` warnings or clock refcount leaks.
   - Guard suspend (`mtk_vcodec_enc_suspend`) against active `enc_hw_refcnt[i] > 0`.
   - Populate `dev->vcu_plat_dev` lazily in `fops_vcodec_open()` when VCU probes
     after VENC.
   - Skip `mtk_dma_sync_sg_range()` in `vb2ops_venc_buf_finish()` when
     `bytesused == 0` (EOS/flush buffers), eliminating benign error spam.
2. mtk-vcodec-dec.ko:
   - Rebuilt against updated `mtk_vcodec_drv.h` for header consistency.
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

V22_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v22')
V23_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v23')
WORK = os.path.join(V23_DIR, '_work')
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


def check_venc_kcfi(ko_path):
    wsl_ko = to_wsl_path(ko_path)
    script = f"""
import subprocess, re
s = subprocess.check_output(['llvm-objdump-19', '-d', '{wsl_ko}'], text=True)
lines = s.splitlines()
expected = {{
    'venc_encode_prepare': 'be31284e',
    'venc_encode_unprepare': 'be31284e',
    'mtk_vcodec_gce_timeout_dump': '0ef81b7d',
}}
for fn, want in expected.items():
    found = None
    for idx, l in enumerate(lines):
        if f'<{{fn}}>:' in l:
            for back in range(1, 5):
                if idx - back < 0:
                    break
                m = re.search(r'\\.word\\s+0x([0-9a-f]{{8}})', lines[idx - back])
                if m:
                    found = m.group(1)
                    break
            break
    assert found == want, f'KCFI mismatch for {{fn}}: got {{found}}, want {{want}}'
    print(f'  [OK] KCFI {{fn}} = 0x{{found}}')
"""
    out = run_checked(['wsl', '-d', 'Ubuntu-24.04', '-u', 'root', 'python3', '-c', script])
    return out.strip()


print('=== 1. VERIFYING v23 KERNEL MODULES ===')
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

print(check_venc_kcfi(NEW_VENC))

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v23.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V22_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)

mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
shutil.copy2(NEW_DRM_COMPAT, os.path.join(mod_dir, 'drm_a12_compat.ko'))
shutil.copy2(NEW_VDEC, os.path.join(mod_dir, 'mtk-vcodec-dec.ko'))
shutil.copy2(NEW_VENC, os.path.join(mod_dir, 'mtk-vcodec-enc.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V22_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V22_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V23_DIR, 'vendor_dlkm_612_v23.img')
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
print(f'  vendor_dlkm_612_v23.img size: {dlkm_sz:,} B / {VENDOR_DLKM_MAX_BYTES:,} B (headroom: {headroom:,} B)')
assert dlkm_sz <= VENDOR_DLKM_MAX_BYTES, f'Exceeds max size: {dlkm_sz}'

sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])
print('  [VERIFIED] EROFS superblock & extract.erofs -p integrity check PASSED!')

manifest = {
    'build': 'phase1_stock612_v23',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'unchanged_partitions': {
        'boot_a': 'builds/phase1_stock612_v18/boot_612_v18_ksun.img',
        'vendor_boot_a': 'builds/phase1_stock612_v17/vendor_boot_612_v17.img',
        'dtbo_a': 'builds/phase1_stock612_v18/dtbo_612_v18.img',
    },
    'changes_vs_v22': [
        'mtk-vcodec-enc.ko: refcounted venc_encode_prepare/unprepare (enc_prepare_mutex + enc_hw_refcnt) matching stock A16 (6.12) mtk-vcodec-enc.ko — eliminates Unbalanced enable for IRQ 449 warnings and VENC clock/LARB7 leaks',
        'mtk-vcodec-enc.ko: guard mtk_vcodec_enc_suspend against active enc_hw_refcnt and lazily resolve dev->vcu_plat_dev on open',
        'mtk-vcodec-enc.ko: skip mtk_dma_sync_sg_range for 0-byte EOS/flush capture buffers',
        'mtk-vcodec-dec.ko: rebuilt against updated mtk_vcodec_drv.h',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'mtk-vcodec-dec.ko': {'size': os.path.getsize(NEW_VDEC), 'sha256': sha256_file(NEW_VDEC)},
        'mtk-vcodec-enc.ko': {'size': os.path.getsize(NEW_VENC), 'sha256': sha256_file(NEW_VENC)},
        'vendor_dlkm_612_v23.img': {
            'size': dlkm_sz,
            'max_bytes': VENDOR_DLKM_MAX_BYTES,
            'headroom_bytes': headroom,
            'sha256': sha256_file(dlkm_out),
        },
    },
}
open(os.path.join(V23_DIR, 'manifest.json'), 'w', encoding='utf-8').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
