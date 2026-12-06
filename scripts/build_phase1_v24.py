#!/usr/bin/env python3
"""
Phase 1 v24 Builder — Peripheral Parity Release (`dtbo_612_v24.img` + `vendor_dlkm_612_v24.img`)

Changes vs v23:
1. dtbo_612_v24.img (based on dtbo_612_v18.img):
   - fragment@35 (`aw87xxx_pa@58` / `@59`): restore A15 stock `dev_index` mapping
     (`@58 -> 0x00`, `@59 -> 0x01`, fixing swapped earpiece vs main speaker PA calibration).
   - fragment@70 (`aw22xxx_led@6a`): restore A15 stock `aw22xxx,imax = <0x06>` (was `<0x08>`).
   - fragment@81 (keypad): restore A15 stock `mediatek,hw-recovery-key = <0x11>` and
     `mediatek,hw-factory-key = <0x00>` (were swapped).
   - Retains v18 100% OLED brightness scale (`max-brightness = <0xff>`, `max-hw-brightness = <0xfff>`).
2. vendor_dlkm_612_v24.img (based on vendor_dlkm_612_v23.img):
   - drm_a12_compat.ko:
     * Persist kernfs mode/uid/gid (`0666 system:system`, `ATTR_FORCE`) and apply exact A12
       SELinux file contexts via `__vfs_setxattr_noperm` (zero sepolicy edits) for:
       - `/sys/devices/platform/odm/odm:tran_led_core/tran_led_cmd` -> `u:object_r:sysfs_tran_led_file:s0`
       - `/sys/devices/platform/odm/odm:tran_led_core/tran_led_check` -> `u:object_r:sysfs_tran_led_file:s0`
       - `/sys/devices/platform/11ed0000.i2c/i2c-0/0-006a/tran_led_cmd` -> `u:object_r:sysfs_tran_led_file:s0`
       - `/sys/devices/platform/charger/OTG_CTL` -> `u:object_r:sysfs_OTG_CTL_file:s0`
     * Fix late-probe `/dev/aw8697_haptic` permissions (`0666 system:system`) for RichTap HD haptics.
     * Add multi-pass post-boot re-verification (+2s, +5s, +10s, +20s) so ueventd coldboot/hotplug
       cannot overwrite relabeled sysfs nodes or late-probe devnodes.
   - Keeps v23 verified `mtk-vcodec-dec.ko` and `mtk-vcodec-enc.ko` (zero-warning HW VDEC/VENC).
"""
import os
import re
import struct
import shutil
import subprocess
import hashlib
import json
import datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
DTC = os.path.join(TOOLS, 'dtc.exe')
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V17_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v17')
V18_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v18')
V23_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v23')
V24_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v24')
WORK = os.path.join(V24_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_DRM_COMPAT = os.path.join(BASE, 'phase2', 'out', 'drm_a12_compat.ko')
NEW_VDEC = os.path.join(BASE, 'phase2', 'sources', 'mtk_vcodec_v1', 'mtk-vcodec-dec.ko')
NEW_VENC = os.path.join(BASE, 'phase2', 'sources', 'mtk_vcodec_v1', 'mtk-vcodec-enc.ko')

VENDOR_DLKM_MAX_BYTES = 26669056
DTBO_PARTITION_BYTES = 8388608

DTC_FLAGS = [
    '-Wno-unit_address_vs_reg', '-Wno-simple_bus_reg', '-Wno-graph_child_address',
    '-Wno-pwms_property', '-Wno-avoid_unnecessary_addr_size', '-Wno-alias_paths',
    '-Wno-unique_unit_address', '-Wno-gpios_property', '-Wno-interrupts_property',
]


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


def wrap_dt_table(fdt_bytes, pad_to_size=DTBO_PARTITION_BYTES):
    hdr = struct.pack('>8I', 0xd7b7ab1e, 32 + 32 + len(fdt_bytes), 32, 32, 1, 32, 0, 0)
    ent = struct.pack('>8I', len(fdt_bytes), 64, 0, 0, 0, 0, 0, 0)
    out = hdr + ent + fdt_bytes
    if pad_to_size:
        assert len(out) <= pad_to_size, f'DTBO image {len(out)} exceeds {pad_to_size}'
        out += b'\x00' * (pad_to_size - len(out))
    return out


def verify_module_wsl(ko_path):
    wsl_script = to_wsl_path(os.path.join(BASE, 'phase2', 'scripts', 'verify_module_abi.py'))
    wsl_ko = to_wsl_path(ko_path)
    out = run_checked([
        'wsl', '-d', 'Ubuntu-24.04', '-u', 'root',
        'python3', wsl_script, '--objdump', 'llvm-objdump-19', wsl_ko,
    ])
    assert 'this_module size: 1600' in out, f'Bad this_module size:\n{out}'
    assert '0 missing | 0 mismatch' in out, f'ABI import mismatch:\n{out}'
    assert 'UBSAN brk #0x55 traps: 0' in out, f'UBSAN traps found:\n{out}'
    assert '[PASS]' in out, f'ABI check failed:\n{out}'
    return out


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
    return run_checked(['wsl', '-d', 'Ubuntu-24.04', '-u', 'root', 'python3', '-c', script]).strip()


print('=== 1. PATCHING & BUILDING dtbo_612_v24.img ===')
dtbo_dts = open(os.path.join(V18_DIR, '_work', 'dtbo_v18.dts'), encoding='utf-8').read()

patches = [
    (
        'aw87xxx_pa@58/@59 dev_index swap fix',
        (
            '\t\t\taw87xxx_pa@58 {\n'
            '\t\t\t\tcompatible = "awinic,aw87xxx_pa";\n'
            '\t\t\t\treg = <0x58>;\n'
            '\t\t\t\tdev_index = <0x01>;\n'
            '\t\t\t\tstatus = "okay";\n'
            '\t\t\t};\n'
            '\n'
            '\t\t\taw87xxx_pa@59 {\n'
            '\t\t\t\tcompatible = "awinic,aw87xxx_pa";\n'
            '\t\t\t\treg = <0x59>;\n'
            '\t\t\t\tdev_index = <0x00>;\n'
            '\t\t\t\tstatus = "okay";\n'
            '\t\t\t};'
        ),
        (
            '\t\t\taw87xxx_pa@58 {\n'
            '\t\t\t\tcompatible = "awinic,aw87xxx_pa";\n'
            '\t\t\t\treg = <0x58>;\n'
            '\t\t\t\tdev_index = <0x00>;\n'
            '\t\t\t\tstatus = "okay";\n'
            '\t\t\t};\n'
            '\n'
            '\t\t\taw87xxx_pa@59 {\n'
            '\t\t\t\tcompatible = "awinic,aw87xxx_pa";\n'
            '\t\t\t\treg = <0x59>;\n'
            '\t\t\t\tdev_index = <0x01>;\n'
            '\t\t\t\tstatus = "okay";\n'
            '\t\t\t};'
        ),
    ),
    (
        'aw22xxx_led imax 0x08 -> 0x06 (A15 factory spec)',
        (
            '\t\t\t\taw22xxx,led {\n'
            '\t\t\t\t\taw22xxx,name = "aw22xxx_led";\n'
            '\t\t\t\t\taw22xxx,imax = <0x08>;'
        ),
        (
            '\t\t\t\taw22xxx,led {\n'
            '\t\t\t\t\taw22xxx,name = "aw22xxx_led";\n'
            '\t\t\t\t\taw22xxx,imax = <0x06>;'
        ),
    ),
    (
        'keypad hw-recovery-key / hw-factory-key swap fix',
        (
            '\t\t\tmediatek,hw-recovery-key = <0x00>;\n'
            '\t\t\tmediatek,hw-factory-key = <0x11>;'
        ),
        (
            '\t\t\tmediatek,hw-recovery-key = <0x11>;\n'
            '\t\t\tmediatek,hw-factory-key = <0x00>;'
        ),
    ),
]

for desc, old, new in patches:
    cnt = dtbo_dts.count(old)
    assert cnt == 1, f'Expected exactly 1 match for "{desc}", found {cnt}'
    dtbo_dts = dtbo_dts.replace(old, new, 1)
    print(f'  [OK] Applied DTBO patch: {desc}')

dtbo_v24_dts = os.path.join(WORK, 'dtbo_v24.dts')
dtbo_v24_dtb = os.path.join(WORK, 'dtbo_v24.dtb')
dtbo_v24_rt_dts = os.path.join(WORK, 'dtbo_v24_rt.dts')
open(dtbo_v24_dts, 'w', encoding='utf-8', newline='\n').write(dtbo_dts)
run_checked([DTC, '-I', 'dts', '-O', 'dtb'] + DTC_FLAGS + ['-o', dtbo_v24_dtb, dtbo_v24_dts])
dtbo_fdt = open(dtbo_v24_dtb, 'rb').read()
assert dtbo_fdt[:4] == b'\xd0\x0d\xfe\xed', 'Invalid FDT magic in dtbo_v24.dtb'

# Round-trip decompile verification
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtbo_v24_rt_dts, dtbo_v24_dtb])
rt_txt = open(dtbo_v24_rt_dts, encoding='utf-8').read()
for must in (
    'max-brightness = <0xff>;',
    'max-hw-brightness = <0xfff>;',
    'aw22xxx,imax = <0x06>;',
    'mediatek,hw-recovery-key = <0x11>;',
    'mediatek,hw-factory-key = <0x00>;',
):
    assert must in rt_txt, f'Missing in round-trip dtbo_v24_rt.dts: {must}'

dtbo_out = os.path.join(V24_DIR, 'dtbo_612_v24.img')
open(dtbo_out, 'wb').write(wrap_dt_table(dtbo_fdt, DTBO_PARTITION_BYTES))
print(f'  Compiled {dtbo_out}: fdt={len(dtbo_fdt):,} B, img={os.path.getsize(dtbo_out):,} B')

print('\n=== 2. REAL fdtoverlay VERIFICATION (A15 lk_dtb + dtb_v17) ===')
wsl_v17_work = to_wsl_path(os.path.join(V17_DIR, '_work'))
wsl_v24_work = to_wsl_path(WORK)
out_ov = run_checked([
    'wsl', '-d', 'Ubuntu-24.04', '--', 'bash', '-c',
    f'set -e; '
    f'fdtoverlay -i {wsl_v17_work}/lk_dtb_0_test.dtb -o {wsl_v24_work}/merged_lk.dtb {wsl_v24_work}/dtbo_v24.dtb; '
    f'fdtoverlay -i {wsl_v17_work}/dtb_v17.dtb -o {wsl_v24_work}/merged_v24.dtb {wsl_v24_work}/dtbo_v24.dtb; '
    f'echo FDTOVERLAY_OK'
])
assert 'FDTOVERLAY_OK' in out_ov
merged_dts = os.path.join(WORK, 'merged_v24.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', merged_dts, os.path.join(WORK, 'merged_v24.dtb')])
mtxt = open(merged_dts, encoding='utf-8').read()
for must in (
    'max-brightness = <0xff>;',
    'max-hw-brightness = <0xfff>;',
    'aw22xxx,imax = <0x06>;',
    'mediatek,hw-recovery-key = <0x11>;',
    'mediatek,hw-factory-key = <0x00>;',
    'cam1_enable_sensor = "gc32e1_mipi_raw";',
):
    assert must in mtxt, f'Missing in merged_v24.dts:\n{must}'
for node_name, want_idx in (('aw87xxx_pa@58', '0x00'), ('aw87xxx_pa@59', '0x01')):
    m = re.search(rf'{re.escape(node_name)}\s*\{{([^}}]*)\}}', mtxt, re.S)
    assert m and f'dev_index = <{want_idx}>;' in m.group(1), (
        f'{node_name} missing dev_index = <{want_idx}> in merged_v24.dts'
    )
print('  [VERIFIED] Real fdtoverlay PASSED on BOTH A15 lk_dtb and dtb_v17 with all 3 DTBO fixes + v18 brightness intact!')

print('\n=== 3. VERIFYING v24 KERNEL MODULES ===')
for label, path in [
    ('drm_a12_compat.ko', NEW_DRM_COMPAT),
    ('mtk-vcodec-dec.ko', NEW_VDEC),
    ('mtk-vcodec-enc.ko', NEW_VENC),
]:
    out_abi = verify_module_wsl(path)
    imp_line = [l.strip() for l in out_abi.splitlines() if l.strip().startswith('Imports:')][0]
    print(f'  [OK] {label:20s} ({os.path.getsize(path):>7,} B) | {imp_line} | UBSAN brk=0')
print(check_venc_kcfi(NEW_VENC))

print('\n=== 4. STAGING & PACKING vendor_dlkm_612_v24.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V23_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)

mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
shutil.copy2(NEW_DRM_COMPAT, os.path.join(mod_dir, 'drm_a12_compat.ko'))
shutil.copy2(NEW_VDEC, os.path.join(mod_dir, 'mtk-vcodec-dec.ko'))
shutil.copy2(NEW_VENC, os.path.join(mod_dir, 'mtk-vcodec-enc.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V23_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V23_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V24_DIR, 'vendor_dlkm_612_v24.img')
if os.path.exists(dlkm_out):
    os.remove(dlkm_out)
out = run_checked([
    MKFS_EROFS, '-zlz4hc,9', '-T', '1230768000',
    '--mount-point=/vendor_dlkm',
    f'--fs-config-file={fs_cfg_path}',
    f'--file-contexts={fc_path}',
    dlkm_out, dlkm_stage,
])
print(out.strip().splitlines()[-6:])

dlkm_sz = os.path.getsize(dlkm_out)
headroom = VENDOR_DLKM_MAX_BYTES - dlkm_sz
print(f'  vendor_dlkm_612_v24.img size: {dlkm_sz:,} B / {VENDOR_DLKM_MAX_BYTES:,} B (headroom: {headroom:,} B)')
assert dlkm_sz <= VENDOR_DLKM_MAX_BYTES, f'Exceeds max size: {dlkm_sz}'

sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])
print('  [VERIFIED] EROFS superblock & extract.erofs -p integrity check PASSED!')

manifest = {
    'build': 'phase1_stock612_v24',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'unchanged_partitions': {
        'boot_a': 'builds/phase1_stock612_v18/boot_612_v18_ksun.img',
        'vendor_boot_a': 'builds/phase1_stock612_v17/vendor_boot_612_v17.img',
    },
    'changes_vs_v23': [
        'dtbo_a: fix swapped aw87xxx_pa@58 (dev_index=0) and aw87xxx_pa@59 (dev_index=1) stereo speaker PA mapping',
        'dtbo_a: restore A15 stock aw22xxx,imax = <0x06> on Active Halo LED controller',
        'dtbo_a: fix swapped keypad mediatek,hw-recovery-key (0x11) and mediatek,hw-factory-key (0x00)',
        'vendor_dlkm_a (drm_a12_compat.ko): persist 0666 system:system via kernfs setattr(ATTR_FORCE) and apply stock A12 SELinux labels via __vfs_setxattr_noperm for Active Halo (odm:tran_led_core/tran_led_cmd, tran_led_check, 0-006a/tran_led_cmd) and USB OTG (charger/OTG_CTL)',
        'vendor_dlkm_a (drm_a12_compat.ko): fix late-probe /dev/aw8697_haptic permissions (0666 system:system) for RichTap HD haptics',
        'vendor_dlkm_a (drm_a12_compat.ko): add multi-pass post-boot re-verification (+2s, +5s, +10s, +20s) to guard against ueventd coldboot/hotplug restorecon races',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'mtk-vcodec-dec.ko': {'size': os.path.getsize(NEW_VDEC), 'sha256': sha256_file(NEW_VDEC)},
        'mtk-vcodec-enc.ko': {'size': os.path.getsize(NEW_VENC), 'sha256': sha256_file(NEW_VENC)},
        'dtbo_612_v24.img': {
            'size': os.path.getsize(dtbo_out),
            'fdt_bytes': len(dtbo_fdt),
            'sha256': sha256_file(dtbo_out),
        },
        'vendor_dlkm_612_v24.img': {
            'size': dlkm_sz,
            'max_bytes': VENDOR_DLKM_MAX_BYTES,
            'headroom_bytes': headroom,
            'sha256': sha256_file(dlkm_out),
        },
    },
}
open(os.path.join(V24_DIR, 'manifest.json'), 'w', encoding='utf-8').write(json.dumps(manifest, indent=2))
print('\n=== MANIFEST ===')
print(json.dumps(manifest, indent=2))
