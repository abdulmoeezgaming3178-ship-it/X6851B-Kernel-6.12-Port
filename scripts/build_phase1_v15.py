#!/usr/bin/env python3
"""
Phase 1 v15 Builder — Post-boot stabilization (fixes system_server libvintf crash, Wi-Fi, and Battery)!

In v14, Linux 6.12.38 booted all the way to full 120Hz XOS 15 UI with PowerVR BXM-8-256 OpenGL ES 3.2
(sys.boot_completed=1, composer@2.3 and SurfaceFlinger rock-solid with zero crashes).
Live post-boot diagnostics revealed 3 crisp, surgical fixes packed into v15:

1. system_server soft-reboot every ~30s (causing screen-off / RescueParty):
   - Android 15 libvintf.so (RuntimeInfo::gkiAndroidReleaseToLevel) hard-aborts on "-android16-" in uname -r.
   - drm_a12_compat.ko now rewrites "-android16-" -> "-android15-" in init_uts_ns.name.release in-place
     (uname -r = 6.12.38-android15-5-..., passes libvintf Level::V / 202404, keeps VERMAGIC_STRING untouched).

2. Wi-Fi (cfg80211 / wlan_drv_gen4m_6855.ko not loaded):
   - rfkill.ko and libarc4.ko in vendor_dlkm carried GKI signatures from build gcc51d883045d instead of
     our running boot_612_v1.img (gb575a0b6e647-ab14355190), causing -ENOKEY and blocking cfg80211/wlan_drv.
   - Replace rfkill.ko, libarc4.ko, and zsmalloc.ko with their exact ab14355190-signed copies from
     stock_a16/unpacked/system_dlkm, and order rfkill.ko before cfg80211.ko and libarc4.ko before mac80211.ko.

3. Battery reporting 0% / present=false in health@2.1-service:
   - tc_battery.ko was at line 221 of vendor_dlkm/modules.load, probing /sys/class/power_supply/battery
     AFTER class hal started android.hardware.health@2.1-service (whose BatteryMonitor::init() scans once).
   - Move the 15 zero-external-dep battery/gauge/charger modules to lines 2-16 of modules.load (right after
     drm_a12_compat.ko) so /sys/class/power_supply/battery is ready during early-init before health@2.1 starts.
"""
import os, glob, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V14_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v14')
V15_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v15')
SYS_DLKM_DIR = os.path.join(BASE, 'stock_a16', 'unpacked', 'system_dlkm')
WORK = os.path.join(V15_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_DRM_COMPAT = os.path.join(BASE, 'phase2', 'out', 'drm_a12_compat.ko')

EARLY_BATTERY_MODS = [
    'tc_common_class.ko',
    'tc_adapter_class.ko',
    'tc_algorithm_class.ko',
    'tc_charger_class.ko',
    'tc_misc_intf.ko',
    'tc_auto_test.ko',
    'pd_dbg_info.ko',
    'tcpc_class.ko',
    'tc_tcpc.ko',
    'tcpc_mt6375.ko',
    'mt6375-charger.ko',
    'tc_chg_type_det.ko',
    'mt6375-battery.ko',
    'tc_gauge.ko',
    'tc_battery.ko',
]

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


print('=== 1. VERIFYING v15 drm_a12_compat.ko ===')
out_abi = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_DRM_COMPAT])
assert 'this_module size: 1600' in out_abi and '0 missing | 0 mismatch' in out_abi, out_abi
print('[drm_a12_compat.ko] OK (' + out_abi.splitlines()[1].strip() + ')')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v15.img ===')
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
#  1. drm_a12_compat.ko (patches utsname android16->android15 + DRM A12 compat)
#  2. 15 early battery/gauge/charger modules (ready before health-hal-2-1 starts!)
#  3. rfkill.ko -> cfg80211.ko -> libarc4.ko -> mac80211.ko (ready before wmt_loader / wlan_drv!)
#  4. All remaining modules in their existing verified order
ml_path = os.path.join(mod_dir, 'modules.load')
orig_ml = [l.strip() for l in open(ml_path, 'r', newline='\n').read().splitlines() if l.strip()]
promoted = ['drm_a12_compat.ko'] + EARLY_BATTERY_MODS + EARLY_WIFI_MODS
promoted_set = set(promoted)
for m in promoted:
    assert os.path.exists(os.path.join(mod_dir, m)), f'Missing promoted module {m}'
rest = [m for m in orig_ml if m not in promoted_set]
new_ml = promoted + rest
assert len(new_ml) == len(set(new_ml)), 'Duplicate module in modules.load!'
open(ml_path, 'w', newline='\n').write('\n'.join(new_ml) + '\n')
print(f'Reordered modules.load: {len(new_ml)} modules (promoted {len(promoted)} early DRM/battery/Wi-Fi modules)')

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V14_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V14_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V15_DIR, 'vendor_dlkm_612_v15.img')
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
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v15.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v15',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v14': [
        'drm_a12_compat.ko: rewrite "-android16-" -> "-android15-" in init_uts_ns.name.release in-place so Android 15 libvintf RuntimeInfo::gkiAndroidReleaseToLevel(15) returns Level::V (202404) instead of aborting system_server',
        'vendor_dlkm: replace rfkill.ko, libarc4.ko, zsmalloc.ko with exact ab14355190-signed copies from stock_a16 system_dlkm, fixing -ENOKEY and unblocking cfg80211/mac80211/wlan_drv_gen4m_6855.ko (Wi-Fi)',
        'vendor_dlkm: promote 15 battery/gauge/charger modules + rfkill/cfg80211/libarc4/mac80211 to top of modules.load so /sys/class/power_supply/battery is probed before health-hal-2-1 starts',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'vendor_dlkm_612_v15.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V15_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
