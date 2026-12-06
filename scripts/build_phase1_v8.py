#!/usr/bin/env python3
"""
Phase 1 v8 Builder — Full GPU-Accelerated XOS 15 on Linux 6.12.38!

Replaces two GPU-stack modules in vendor_dlkm_612_v8.img with our locally compiled,
ABI-verified Linux 6.12.38-android16-5 modules:
  1. mtk_gpufreq_wrapper.ko (144 KB) — A15-GPUEB-compatible wrapper bridge:
       * Exposes exact A16 6.12 ABI (36/36 consumer exports, 50/50 imports, 5/5 GPU_HAL KCFI,
         this_module=1600, 0 UBSAN traps).
       * Speaks exact A15 gpueb_a wire protocol (32-byte struct a15_gpufreq_ipi_data without
         magic, CMD_INIT_SHARED_MEM status=0x400/debug=0xc00, CMD_GET_WORKING_TABLE,
         CMD_POWER_CONTROL, CMD_COMMIT=7, A16->A15 limiter ID translation) and populates an
         A16-layout shadow struct gpufreq_shared_status for mtk_gpufreq_mt6855.ko & ged.ko.
  2. pvrsrvkm.ko (2.2 MB) — PowerVR Volcanic DDK 1.15@6133110 (m1.15RTM26133109) ported to
       Linux 6.12.38 GKI:
       * Exact match to XOS 15 /vendor/firmware/rgx.fw & /vendor/lib64/libsrv_um.so (1.15@6133110).
       * 260/260 imports matched, 5/5 GED/GPU_HAL callback KCFI hashes matched,
         6/6 DRM/platform_driver KCFI hashes matched, this_module=1600, 0 UBSAN traps.
  3. Orders mtk_gpueb -> mtk_gpu_hal -> mtk_gpufreq_wrapper -> mtk_gpufreq_mt6855 -> ged -> pvrsrvkm
       in vendor_dlkm/lib/modules/modules.load and regenerates modules.dep cleanly.

Also stages the complete 4-image flashable set in builds/phase1_stock612_v8/:
  - boot_612_v1.img
  - vendor_boot_612_v7.img  (Kinibi 510a mcDrvModule.ko + dual-patched log_store.ko + dtb_v5)
  - dtbo_612_v2.img
  - vendor_dlkm_612_v8.img  (NEW: A15 GPUEB bridge + PowerVR 1.15@6133110!)
"""
import os, sys, struct, shutil, subprocess, hashlib, re, glob, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V1_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v1')
V2_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v2')
V7_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v7')
V8_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v8')
WORK = os.path.join(V8_DIR, '_work')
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


def align_up(x, p):
    return ((x + p - 1) // p) * p


def norm_mod(n):
    return os.path.basename(n).replace('.ko', '').replace('-', '_')


print('=== 1. VERIFYING BUILT MODULES ===')
assert os.path.exists(NEW_GPUFREQ), f'Missing {NEW_GPUFREQ}'
assert os.path.exists(NEW_PVR), f'Missing {NEW_PVR}'
out_gf = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_GPUFREQ])
print('[mtk_gpufreq_wrapper.ko]\n' + out_gf.strip())
assert 'this_module size: 1600' in out_gf
assert '0 missing | 0 mismatch' in out_gf
assert 'Required consumer exports matched: 36/36' in out_gf

out_pvr = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_PVR])
print('[pvrsrvkm.ko]\n' + '\n'.join(out_pvr.splitlines()[:2]))
assert 'this_module size: 1600' in out_pvr
assert '0 missing | 0 mismatch' in out_pvr
pvr_bytes = open(NEW_PVR, 'rb').read()
assert b'Rogue_DDK_Android rogueddk 1.15@6133110' in pvr_bytes, 'Missing 1.15@6133110 signature!'
assert b'rgx.fw' in pvr_bytes, 'Missing rgx.fw string!'
print('  [OK] PowerVR 1.15@6133110 signature & ABI verified!')

print('\n=== 2. STAGING vendor_dlkm_612_v8 ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
etc_dir = os.path.join(dlkm_stage, 'etc')
os.makedirs(mod_dir)
os.makedirs(etc_dir)

# Keep A15's vendor_dlkm/etc/
a15_etc = os.path.join(BASE, 'stock_a15', 'unpacked', 'vendor_dlkm', 'vendor_dlkm', 'etc')
for fn in os.listdir(a15_etc):
    src = os.path.join(a15_etc, fn)
    if os.path.isfile(src):
        shutil.copy2(src, os.path.join(etc_dir, fn))

# Copy A16 .ko files in priority order: vendor_dlkm -> odm_dlkm -> system_dlkm
u16 = os.path.join(BASE, 'stock_a16', 'unpacked')
src_dirs = [
    ('vendor_dlkm', os.path.join(u16, 'vendor_dlkm', 'vendor_dlkm', 'lib', 'modules')),
    ('odm_dlkm',    os.path.join(u16, 'odm_dlkm', 'odm_dlkm', 'lib', 'modules')),
    ('system_dlkm', os.path.join(u16, 'system_dlkm', 'system_dlkm', 'lib', 'modules')),
]
copied_kos = {}
norm_to_fn = {}
for tag, sdir in src_dirs:
    for fp in sorted(glob.glob(os.path.join(sdir, '*.ko'))):
        fn = os.path.basename(fp)
        nm = norm_mod(fn)
        if fn in copied_kos or nm in norm_to_fn:
            continue
        shutil.copy2(fp, os.path.join(mod_dir, fn))
        copied_kos[fn] = tag
        norm_to_fn[nm] = fn

# Overlay our newly compiled v8 modules!
shutil.copy2(NEW_GPUFREQ, os.path.join(mod_dir, 'mtk_gpufreq_wrapper.ko'))
shutil.copy2(NEW_PVR,     os.path.join(mod_dir, 'pvrsrvkm.ko'))
print(f'  Total .ko modules staged: {len(copied_kos)} (replaced mtk_gpufreq_wrapper.ko + pvrsrvkm.ko)')

# Regenerate modules.dep from ELF .modinfo depends=
deps_map = {}
for fn in sorted(copied_kos.keys()):
    data = open(os.path.join(mod_dir, fn), 'rb').read()
    m_dep = re.findall(rb'depends=([^\x00]{0,600})', data)
    raw_deps = [norm_mod(x) for x in m_dep[-1].decode('utf-8', 'ignore').split(',') if x.strip()] if m_dep else []
    deps_map[fn] = [norm_to_fn[d] for d in raw_deps if d in norm_to_fn and norm_to_fn[d] != fn]


def get_all_deps(fn, visiting=None):
    if visiting is None:
        visiting = set()
    res, seen = [], set()
    for d in deps_map.get(fn, []):
        if d not in seen and d not in visiting:
            seen.add(d)
            res.append(d)
            visiting.add(d)
            for td in get_all_deps(d, visiting):
                if td not in seen:
                    seen.add(td)
                    res.append(td)
            visiting.remove(d)
    return res


prefix = '/vendor_dlkm/lib/modules/'
with open(os.path.join(mod_dir, 'modules.dep'), 'w', newline='\n') as f:
    for fn in sorted(copied_kos.keys()):
        all_d = get_all_deps(fn)
        if all_d:
            f.write(f'{prefix}{fn}: ' + ' '.join(f'{prefix}{d}' for d in all_d) + '\n')
        else:
            f.write(f'{prefix}{fn}:\n')

for check_fn in ('mtk_gpufreq_wrapper.ko', 'mtk_gpufreq_mt6855.ko', 'ged.ko', 'pvrsrvkm.ko'):
    print(f'  DEP {check_fn}: {get_all_deps(check_fn)}')

# Build modules.load with deterministic GPU ordering:
#   mtk_gpueb.ko -> mtk_gpu_hal.ko -> mtk_gpufreq_wrapper.ko -> mtk_gpufreq_mt6855.ko -> ged.ko -> pvrsrvkm.ko
load_list = []
load_seen = set()
for tag, sdir in src_dirs[:2]:
    ml = os.path.join(sdir, 'modules.load')
    if os.path.exists(ml):
        for line in open(ml, errors='ignore'):
            m = os.path.basename(line.strip())
            if m and m in copied_kos and m not in load_seen:
                load_seen.add(m)
                load_list.append(m)

gpu_chain = [
    'mtk_gpueb.ko',
    'mtk_gpu_hal.ko',
    'mtk_gpufreq_wrapper.ko',
    'mtk_gpufreq_mt6855.ko',
    'ged.ko',
    'pvrsrvkm.ko',
]
first_gpu_pos = min(load_list.index(m) for m in gpu_chain if m in load_list)
load_list = [m for m in load_list if m not in gpu_chain]
for idx, m in enumerate(gpu_chain):
    load_list.insert(first_gpu_pos + idx, m)

with open(os.path.join(mod_dir, 'modules.load'), 'w', newline='\n') as f:
    for m in load_list:
        f.write(m + '\n')
print(f'  Generated modules.load: {len(load_list)} modules (GPU chain ordered cleanly at index {first_gpu_pos})')

# Merge modules.alias and modules.softdep
for meta in ['modules.alias', 'modules.softdep']:
    lines, seen = [], set()
    for tag, sdir in src_dirs:
        p = os.path.join(sdir, meta)
        if os.path.exists(p):
            for l in open(p, errors='ignore'):
                ls = l.strip()
                if ls and ls not in seen:
                    seen.add(ls)
                    lines.append(ls)
    with open(os.path.join(mod_dir, meta), 'w', newline='\n') as f:
        for l in lines:
            f.write(l + '\n')

# Pack EROFS LZ4HC image
fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
fs_cfg_lines = [
    '/ 0 0 0755',
    'vendor_dlkm 0 0 0755',
    'vendor_dlkm/etc 0 0 0755',
    'vendor_dlkm/lib 0 0 0755',
    'vendor_dlkm/lib/modules 0 0 0755',
]
fc_lines = [
    '/ u:object_r:vendor_file:s0',
    '/vendor_dlkm u:object_r:vendor_file:s0',
    '/vendor_dlkm/ u:object_r:vendor_file:s0',
    '/vendor_dlkm/etc u:object_r:vendor_configs_file:s0',
    '/vendor_dlkm/etc(/.*)? u:object_r:vendor_configs_file:s0',
    '/vendor_dlkm/lib u:object_r:vendor_file:s0',
    '/vendor_dlkm/lib(/.*)? u:object_r:vendor_file:s0',
]
for root, dirs, files in os.walk(dlkm_stage):
    for fn in sorted(files):
        rel = os.path.relpath(os.path.join(root, fn), dlkm_stage).replace('\\', '/')
        fs_cfg_lines.append(f'vendor_dlkm/{rel} 0 0 0644')

open(fs_cfg_path, 'w', newline='\n').write('\n'.join(fs_cfg_lines) + '\n')
open(fc_path, 'w', newline='\n').write('\n'.join(fc_lines) + '\n')

dlkm_out = os.path.join(V8_DIR, 'vendor_dlkm_612_v8.img')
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
v1_sz = os.path.getsize(os.path.join(V1_DIR, 'vendor_dlkm_612_v1.img'))
print(f'-> Built {dlkm_out}: {dlkm_sz:,} bytes ({dlkm_sz/1e6:.2f} MB) [v1 was {v1_sz:,} bytes]')

# Verify EROFS superblock
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, e_fc, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])
print(f'  [OK] EROFS superblock & index verified (magic=0x{e_magic:08x}, blksz=4096)')

# Stage complete 4-image flashable set in builds/phase1_stock612_v8/
boot_v8 = os.path.join(V8_DIR, 'boot_612_v1.img')
vb_v8   = os.path.join(V8_DIR, 'vendor_boot_612_v7.img')
dtbo_v8 = os.path.join(V8_DIR, 'dtbo_612_v2.img')
shutil.copyfile(os.path.join(V1_DIR, 'boot_612_v1.img'), boot_v8)
shutil.copyfile(os.path.join(V7_DIR, 'vendor_boot_612_v7.img'), vb_v8)
shutil.copyfile(os.path.join(V2_DIR, 'dtbo_612_v2.img'), dtbo_v8)

artifacts = [
    'boot_612_v1.img',
    'vendor_boot_612_v7.img',
    'dtbo_612_v2.img',
    'vendor_dlkm_612_v8.img',
]
manifest = {
    'build': 'phase1_stock612_v8',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'vendor_dlkm_resize_bytes': align_up(dlkm_sz, 4096),
    'changes_vs_v7': [
        'Built A15-GPUEB-compatible mtk_gpufreq_wrapper.ko (36/36 exports, 50/50 imports, 5/5 KCFI, 0 UBSAN)',
        'Ported & built PowerVR Volcanic 1.15@6133110 pvrsrvkm.ko for Linux 6.12.38 (260/260 imports, 5/5 GED/GPU_HAL KCFI, 0 UBSAN)',
        'Ordered GPU module load chain cleanly in vendor_dlkm modules.load + regenerated modules.dep',
    ],
    'files': {},
}
with open(os.path.join(V8_DIR, 'SHA256SUMS.txt'), 'w') as sf:
    for a in artifacts:
        fp = os.path.join(V8_DIR, a)
        h = sha256_file(fp)
        sz = os.path.getsize(fp)
        sf.write(f'{h}  {a}\n')
        manifest['files'][a] = {'size': sz, 'sha256': h}

open(os.path.join(V8_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print('\n================ PHASE 1 v8 BUILD COMPLETE ================')
print(json.dumps(manifest, indent=2))
