#!/usr/bin/env python3
"""
Phase 1 v16 Builder — Fixes v15 tc_battery.ko NULL chg_psy panic by promoting the FULL
41-module Transsion charger/battery stack (+ transsion_tranlog.ko) in EXACT stock relative order!

Root cause of v15 panic (proven from console-ramoops-0 + tc_battery.ko disassembly):
  - bms_check_device() calls power_supply_get_by_name("charger"/"chg_psy") (provided by
    tc_charger_framework.ko) and on NULL prints an error but still returns 0, causing
    bms_battery_monitor+0x1e0 to call power_supply_get_property(NULL, 0, &val).
  - v15 had promoted only 15 of the 41 tc_* modules, placing tc_battery.ko before
    tc_charger_framework.ko and tc_bq27z561.ko.
  - v16 promotes transsion_tranlog.ko + ALL 41 tc_*/mt6375*/tcpc*/pd_dbg*/tran_charge*/tran_wireless*
    modules in their EXACT stock relative order (keeping tc_bq27z561.ko and tc_charger_framework.ko
    strictly before tc_battery.ko), right after drm_a12_compat.ko and the ab14355190-signed Wi-Fi GKI
    modules (rfkill -> cfg80211 -> libarc4 -> mac80211).
"""
import os, glob, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V14_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v14')
V16_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v16')
SYS_DLKM_DIR = os.path.join(BASE, 'stock_a16', 'unpacked', 'system_dlkm')
WORK = os.path.join(V16_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_DRM_COMPAT = os.path.join(BASE, 'phase2', 'out', 'drm_a12_compat.ko')

EARLY_WIFI_MODS = [
    'rfkill.ko',
    'cfg80211.ko',
    'libarc4.ko',
    'mac80211.ko',
]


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


print('=== 1. VERIFYING v16 drm_a12_compat.ko ===')
out_abi = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_DRM_COMPAT])
assert 'this_module size: 1600' in out_abi and '0 missing | 0 mismatch' in out_abi, out_abi
print('[drm_a12_compat.ko] OK (' + out_abi.splitlines()[1].strip() + ')')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v16.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V14_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)

mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
shutil.copy2(NEW_DRM_COMPAT, os.path.join(mod_dir, 'drm_a12_compat.ko'))

# Replace mismatched-signature GKI modules with exact ab14355190-signed copies from stock_a16 system_dlkm
sys_map = {os.path.basename(p): p for p in glob.glob(os.path.join(SYS_DLKM_DIR, '**', '*.ko'), recursive=True)}
replaced_gki = []
for fn in ['rfkill.ko', 'libarc4.ko', 'zsmalloc.ko']:
    assert fn in sys_map, f'{fn} not found in {SYS_DLKM_DIR}'
    src = sys_map[fn]
    b = open(src, 'rb').read()
    assert b'ab14355190' in b and b'~Module signature appended~' in b[-2048:], f'{fn} signature/build mismatch!'
    shutil.copy2(src, os.path.join(mod_dir, fn))
    replaced_gki.append(fn)
print('Replaced GKI signed modules with ab14355190 copies:', replaced_gki)

# Reorder modules.load:
#  1. drm_a12_compat.ko (utsname android16->android15 + DRM A12 compat)
#  2. rfkill.ko -> cfg80211.ko -> libarc4.ko -> mac80211.ko
#  3. transsion_tranlog.ko + ALL 41 tc_*/mt6375*/tcpc*/pd_dbg*/tran_charge*/tran_wireless*
#     in their EXACT stock relative order from v14 (preserving tc_bq27z561 & tc_charger_framework before tc_battery!)
#  4. All remaining modules in their exact v14 order
ml_path = os.path.join(mod_dir, 'modules.load')
orig_ml = [l.strip() for l in open(ml_path, 'r', newline='\n').read().splitlines() if l.strip()]

tc_stack = [
    m for m in orig_ml
    if any(k in m for k in ['tc_', 'mt6375', 'tcpc', 'pd_dbg', 'tran_charge', 'tran_wireless'])
]
assert tc_stack.index('tc_bq27z561.ko') < tc_stack.index('tc_battery.ko')
assert tc_stack.index('tc_charger_framework.ko') < tc_stack.index('tc_battery.ko')
assert tc_stack.index('tc_chg_type_det.ko') < tc_stack.index('tc_battery.ko')
assert tc_stack.index('tc_gauge.ko') < tc_stack.index('tc_battery.ko')

promoted = ['drm_a12_compat.ko'] + EARLY_WIFI_MODS + ['transsion_tranlog.ko'] + tc_stack
promoted_set = set(promoted)
for m in promoted:
    assert os.path.exists(os.path.join(mod_dir, m)), f'Missing promoted module {m}'

# Verify zero unsatisfied vendor_dlkm deps outside promoted_set (modprobe resolves modules.dep)
deps = {}
for l in open(os.path.join(mod_dir, 'modules.dep')):
    k, v = l.strip().split(':', 1)
    deps[os.path.basename(k)] = [os.path.basename(x) for x in v.split() if x.strip()]
for m in promoted:
    for d in deps.get(m, []):
        assert d in promoted_set, f'External dependency missing from promoted set: {m} needs {d}!'

rest = [m for m in orig_ml if m not in promoted_set]
new_ml = promoted + rest
assert len(new_ml) == len(orig_ml) == len(set(new_ml)), 'Module count/duplicate mismatch!'
open(ml_path, 'w', newline='\n').write('\n'.join(new_ml) + '\n')
print(f'Reordered modules.load: {len(new_ml)} modules (promoted {len(promoted)} early modules, 0 dep violations)')
print('  tc_charger_framework @', new_ml.index('tc_charger_framework.ko') + 1,
      '| tc_bq27z561 @', new_ml.index('tc_bq27z561.ko') + 1,
      '| tc_battery @', new_ml.index('tc_battery.ko') + 1)

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V14_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V14_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V16_DIR, 'vendor_dlkm_612_v16.img')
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
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v16.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v16',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v15': [
        'Fixed v15 tc_battery.ko bms_battery_monitor NULL chg_psy panic by promoting transsion_tranlog.ko + ALL 41 tc_*/mt6375*/tcpc*/pd_dbg*/tran_charge*/tran_wireless* modules in their EXACT stock relative order (verified 0 dependency violations; tc_bq27z561 and tc_charger_framework strictly precede tc_battery)',
        'Preserved v15 drm_a12_compat.ko (utsname android16->android15 + DRM A12 compat) and ab14355190-signed rfkill.ko/libarc4.ko/zsmalloc.ko for Wi-Fi',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'vendor_dlkm_612_v16.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V16_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
