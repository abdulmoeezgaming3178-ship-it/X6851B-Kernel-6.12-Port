#!/usr/bin/env python3
"""
Phase 1 v11 Builder — Fixes Linux 6.12 write-fault SIGSEGV (`VM_MAYWRITE` cleared in `pvr_bridge_k.c`).

In v10, `open("/dev/dri/renderD128")` succeeded, PowerVR firmware `/vendor/firmware/rgx.fw`
loaded and initialized (`pvr_misr` workers spawned), and `gralloc.rogue.so` + `surfaceflinger`
(`IMGeglInitialize`) both mapped GPU PMRs cleanly via `PVRSRV_MMap`.
However, on the very first CPU write (`stp x0, x1, [x8]` inside `RGXCreateDeviceMemContext`),
Linux 6.12 `mm/memory.c:sanitize_fault_flags()` returned `VM_FAULT_SIGSEGV` (`SEGV_MAPERR`) because
`m1.15` `pvr_bridge_k.c` unconditionally cleared `VM_MAYWRITE` even on writable (`VM_WRITE`) VMAs.
Matching `m25.1RTM6715691`, we now only clear `VM_MAYWRITE` when `!BITMASK_HAS(ps_vma->vm_flags, VM_WRITE)`
(and `VM_MAYREAD` when `!BITMASK_HAS(ps_vma->vm_flags, VM_READ)`).
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V10_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v10')
V11_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v11')
WORK = os.path.join(V11_DIR, '_work')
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


print('=== 1. VERIFYING v11 pvrsrvkm.ko ===')
pvr_sz = os.path.getsize(NEW_PVR)
assert pvr_sz < 4_000_000, f'pvrsrvkm.ko ({pvr_sz} B) looks unstripped! Strip debug symbols first.'
out_pvr = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_PVR])
assert 'this_module size: 1600' in out_pvr and '0 missing | 0 mismatch' in out_pvr
print(f'[pvrsrvkm.ko] OK ({pvr_sz:,} B | ' + out_pvr.splitlines()[1].strip() + ')')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v11.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V10_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)
shutil.copy2(NEW_PVR, os.path.join(dlkm_stage, 'lib', 'modules', 'pvrsrvkm.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V10_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V10_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V11_DIR, 'vendor_dlkm_612_v11.img')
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
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v11.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v11',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v10': [
        'pvrsrvkm.ko pvr_bridge_k.c: only clear VM_MAYWRITE when !VM_WRITE (and VM_MAYREAD when !VM_READ), matching m25.1RTM6715691 and fixing Linux 6.12 mm/memory.c sanitize_fault_flags() VM_FAULT_SIGSEGV on first GPU PMR write',
    ],
    'files': {
        'vendor_dlkm_612_v11.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V11_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
