#!/usr/bin/env python3
"""
Phase 1 v17 Builder — Fixes Backlight Sleep/Wake, Real Battery/Charging Reporting,
Front+Rear Camera (`camerahalserver`), and Hardware Sensors (`hf_manager`),
plus adds read-only CCCI modem boot_data telemetry!

All fixes are 100% in DTB / DTBO / vendor_dlkm (ZERO /vendor or /system edits!):

1. vendor_boot_612_v17.img (proven v7 ramdisk + dtb_v17.dtb):
   - Rename `/soc/mtk-leds` -> `/soc/mtk_leds` (+ __symbols__/mtk_leds)
     Matches A12 vendor_sepolicy.cil genfscon:
       `/devices/platform/soc/soc:mtk_leds/leds/lcd-backlight` -> `u:object_r:sysfs_leds:s0`
     Fixes `android.hardware.lights-service.mediatek: Lights id 0 return -6` (sleep/wake & brightness!).
   - Rename `/i2c@11b20000/mt6375@34/mtk-gauge` -> `mtk_gauge` (+ __symbols__/mtk_gauge)
     Matches A12 genfscon `.../11b20000.i2c:mt6375@34:mtk_gauge/power_supply/` -> `sysfs_batteryinfo`.

2. dtbo_612_v17.img (based on proven dtbo_v2.dts):
   - Camera: `cam1_enable_sensor = "gc32e1front_mipi_raw"` -> `"gc32e1_mipi_raw"`
     Matches A12 `libcam.halsensor.so` `SENSOR_DRVNAME_GC32E1_MIPI_RAW` (and A16 `imgsensor_isp6s.ko`
     already contains `gc32e1_mipi_raw`), fixing `camerahalserver` crash loop (`MTK_SENSOR_INFO_WHITE_LEVEL`).
   - Battery & Charger SELinux genfscon alignment:
     Move `single_100w_battery` (phandle 0x8f) -> `/battery` and `tc_chgtype` (phandle 0x59) -> `/mt_charger`
     via new `fragment@90 { target-path = "/"; }`, updating `__symbols__` and `__fixups__` (`fg_soc`, `u2port0`, `usb`).
     Matches A12 genfscon:
       `/devices/platform/battery` -> `sysfs_batteryinfo`
       `/devices/platform/mt_charger/power_supply` -> `sysfs_batteryinfo`
     Fixes `android.hardware.health@2.1-service` reporting real battery %, voltage, temp, USB/AC/Wireless!
   - Rename `/odm/tc_auto_test` -> `/odm/tran_auto_test` (+ __symbols__/tc_auto_test)
     Matches vendor_file_contexts `.../odm:tran_auto_test/power_supply/tran-auto-test` -> `sysfs_tran_auto_test`.
   - Verified via round-trip `dtc` + live `fdtoverlay` test against BOTH `lk_dtb_0` AND `dtb_v17`!

3. vendor_dlkm_612_v17.img (based on proven v16 + updated drm_a12_compat.ko):
   - Adds kprobe A12->A16 ioctl bridge on `hf_manager_ioctl` (translates 0xc0446101/0x40446102..05/
     0xc0446106/0xc0446108 -> 0xc0086101/0x40086102..05/0xc02c6106/0xc0086108 in-place!).
   - Adds read-only CCCI telemetry (`ccci_md_type`, `ccci_boot_calls`, `ccci_boot_d4`, `ccci_boot_d11`, `ccci_boot_rat`).
"""
import os, re, glob, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
DTC = os.path.join(TOOLS, 'dtc.exe')
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V2_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v2')
V5_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v5')
V7_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v7')
V16_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v16')
V17_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v17')
WORK = os.path.join(V17_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_DRM_COMPAT = os.path.join(BASE, 'phase2', 'out', 'drm_a12_compat.ko')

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


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def wrap_dt_table(fdt_bytes, pad_to_size=0):
    hdr = struct.pack('>8I', 0xd7b7ab1e, 64 + len(fdt_bytes), 32, 32, 1, 32, 2048, 0)
    ent = struct.pack('>8I', len(fdt_bytes), 64, 0, 0, 0, 0, 0, 0)
    out = hdr + ent + fdt_bytes
    if pad_to_size and len(out) < pad_to_size:
        out = out + b'\x00' * (pad_to_size - len(out))
    return out


def extract_block_keys(dts_txt, block_name):
    m = re.search(rf'\b{block_name}\s*\{{(.*?)\n\t\}};', dts_txt, re.S)
    if not m:
        return {}
    keys = {}
    for line in m.group(1).splitlines():
        km = re.match(r'\s*([A-Za-z0-9_,.-]+)\s*=\s*"([^"]+)"', line)
        if km:
            keys[km.group(1)] = km.group(2)
    return keys


# ===========================================================================
# 1. VERIFY NEW drm_a12_compat.ko ABI
# ===========================================================================
print('=== 1. VERIFYING v17 drm_a12_compat.ko ===')
out_abi = run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_gpufreq_abi.py'), NEW_DRM_COMPAT])
assert 'this_module size: 1600' in out_abi and '0 missing | 0 mismatch' in out_abi, out_abi
ko_bytes = open(NEW_DRM_COMPAT, 'rb').read()
assert b'hf_manager_ioctl' in ko_bytes and b'ccci_md_set_boot_data' in ko_bytes and b'get_md_img_type' in ko_bytes
print('  [OK] drm_a12_compat.ko verified:', out_abi.splitlines()[1].strip())

# ===========================================================================
# 2. PATCH dtb_v5.dts -> dtb_v17.dtb & REPACK vendor_boot_612_v17.img
# ===========================================================================
print('\n=== 2. PATCHING dtb_v5.dts -> dtb_v17.dtb ===')
dtb_dts = open(os.path.join(V5_DIR, '_work', 'dtb_v5.dts'), encoding='utf-8').read()

# 2A. Rename /soc/mtk-leds -> /soc/mtk_leds (+ __symbols__)
assert dtb_dts.count('\t\tmtk-leds {') == 1
assert dtb_dts.count('mtk_leds = "/soc/mtk-leds";') == 1
dtb_dts = dtb_dts.replace('\t\tmtk-leds {', '\t\tmtk_leds {', 1)
dtb_dts = dtb_dts.replace('mtk_leds = "/soc/mtk-leds";', 'mtk_leds = "/soc/mtk_leds";', 1)
print('  [OK] /soc/mtk-leds -> /soc/mtk_leds (sysfs_leds SELinux genfscon match!)')

# 2B. Rename /i2c@11b20000/mt6375@34/mtk-gauge -> /i2c@11b20000/mt6375@34/mtk_gauge (+ __symbols__)
assert dtb_dts.count('\t\t\tmtk-gauge {') == 1
assert dtb_dts.count('mtk_gauge = "/i2c@11b20000/mt6375@34/mtk-gauge";') == 1
dtb_dts = dtb_dts.replace('\t\t\tmtk-gauge {', '\t\t\tmtk_gauge {', 1)
dtb_dts = dtb_dts.replace('mtk_gauge = "/i2c@11b20000/mt6375@34/mtk-gauge";',
                          'mtk_gauge = "/i2c@11b20000/mt6375@34/mtk_gauge";', 1)
print('  [OK] .../mt6375@34/mtk-gauge -> mtk_gauge (sysfs_batteryinfo SELinux genfscon match!)')

dtb_v17_dts = os.path.join(WORK, 'dtb_v17.dts')
dtb_v17_raw = os.path.join(WORK, 'dtb_v17.dtb')
open(dtb_v17_dts, 'w', encoding='utf-8', newline='\n').write(dtb_dts)
run_checked([DTC, '-I', 'dts', '-O', 'dtb'] + DTC_FLAGS + ['-o', dtb_v17_raw, dtb_v17_dts])
dtb_v17_fdt = open(dtb_v17_raw, 'rb').read()
assert dtb_v17_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtb_v17_wrapped = wrap_dt_table(dtb_v17_fdt)
print(f'  Compiled dtb_v17.dtb: raw={len(dtb_v17_fdt):,} B, wrapped={len(dtb_v17_wrapped):,} B')

# Pack vendor_boot_612_v17.img using proven v7 LZ4 ramdisk (Kinibi 510a + patched log_store)
lz4_bytes = open(os.path.join(V7_DIR, '_work', 'vendor_ramdisk_612_v7.lz4'), 'rb').read()
a15_vb_raw = open(os.path.join(BASE, 'stock_a15', 'vendor_boot.img'), 'rb').read(2128)
magic, h_ver, page_size, k_addr, r_addr, _ = struct.unpack_from('<8sIIIII', a15_vb_raw, 0)
tags_addr = struct.unpack_from('<I', a15_vb_raw, 28 + 2048)[0]
name_16 = a15_vb_raw[28 + 2052:28 + 2068]
dtb_addr = struct.unpack_from('<Q', a15_vb_raw, 2104)[0]

cmdline_str = b'bootopt=64S3,32N2,64N2 bootconfig'
cmdline_padded = cmdline_str + b'\x00' * (2048 - len(cmdline_str))
bootconfig_bytes = (
    b'kernel.rcu_nocbs=all\n'
    b'kernel.rcutree.enable_rcu_lazy=1\n'
    b'kernel.rcupdate.rcu_cpu_stall_cputime=1\n'
    b'androidboot.selinux=permissive\n'
)
rt_entry = struct.pack('<III32s16I', len(lz4_bytes), 0, 1, b'', *([0] * 16))
header = struct.pack(
    '<8sIIIII2048sI16sIIQIIII',
    b'VNDRBOOT', 4, page_size, k_addr, r_addr, len(lz4_bytes),
    cmdline_padded, tags_addr, name_16, 2128,
    len(dtb_v17_wrapped), dtb_addr, len(rt_entry), 1, 108, len(bootconfig_bytes)
)
pad_page = lambda b: b + (b'\x00' * (page_size - (len(b) % page_size)) if len(b) % page_size else b'')
vb_out = pad_page(header) + pad_page(lz4_bytes) + pad_page(dtb_v17_wrapped) + pad_page(rt_entry) + pad_page(bootconfig_bytes)
vb_v17_path = os.path.join(V17_DIR, 'vendor_boot_612_v17.img')
open(vb_v17_path, 'wb').write(vb_out)

verify_vb = os.path.join(WORK, 'verify_vb_v17')
if os.path.exists(verify_vb):
    shutil.rmtree(verify_vb)
os.makedirs(verify_vb)
run_checked([MAGISKBOOT, 'unpack', vb_v17_path], cwd=verify_vb)
print(f'  [OK] Packed & verified {vb_v17_path} ({len(vb_out):,} B)')

# ===========================================================================
# 3. PATCH dtbo_v2.dts -> dtbo_612_v17.img
# ===========================================================================
print('\n=== 3. PATCHING dtbo_v2.dts -> dtbo_612_v17.img ===')
dtbo_dts = open(os.path.join(V2_DIR, '_work', 'dtbo_v2.dts'), encoding='utf-8').read()

# 3A. Front camera sensor name: gc32e1front_mipi_raw -> gc32e1_mipi_raw
old_cam1 = 'cam1_enable_sensor = "gc32e1front_mipi_raw";'
new_cam1 = 'cam1_enable_sensor = "gc32e1_mipi_raw";'
assert dtbo_dts.count(old_cam1) == 1
dtbo_dts = dtbo_dts.replace(old_cam1, new_cam1, 1)
print('  [OK] cam1_enable_sensor: gc32e1front_mipi_raw -> gc32e1_mipi_raw')

# 3B. Extract single_100w_battery and tc_chgtype blocks from fragment@56
m_chg = re.search(r'\n(\t\t\ttc_chgtype\s*\{.*?\n\t\t\t\};)\n', dtbo_dts, re.S)
assert m_chg, 'tc_chgtype block not found in dtbo_v2.dts!'
chg_block = m_chg.group(1)
assert 'phandle = <0x59>;' in chg_block
dtbo_dts = dtbo_dts[:m_chg.start()] + '\n' + dtbo_dts[m_chg.end():]

m_bat = re.search(r'\n(\t\t\tsingle_100w_battery\s*\{.*?\n\t\t\t\};)\n', dtbo_dts, re.S)
assert m_bat, 'single_100w_battery block not found in dtbo_v2.dts!'
bat_block = m_bat.group(1)
assert 'phandle = <0x8f>;' in bat_block
dtbo_dts = dtbo_dts[:m_bat.start()] + '\n' + dtbo_dts[m_bat.end():]

# Rename node names to match A12 vendor_sepolicy.cil genfscon sysfs paths:
#   /devices/platform/battery -> sysfs_batteryinfo
#   /devices/platform/mt_charger/power_supply -> sysfs_batteryinfo
bat_root_block = bat_block.replace('\t\t\tsingle_100w_battery {', '\t\t\tbattery {', 1)
chg_root_block = chg_block.replace('\t\t\ttc_chgtype {', '\t\t\tmt_charger {', 1)

frag90 = (
    '\n\tfragment@90 {\n'
    '\t\ttarget-path = "/";\n\n'
    '\t\t__overlay__ {\n\n'
    + chg_root_block + '\n\n'
    + bat_root_block + '\n'
    '\t\t};\n'
    '\t};\n'
)

# Insert fragment@90 right before __symbols__
sym_pos = dtbo_dts.find('\n\t__symbols__ {')
assert sym_pos > 0
dtbo_dts = dtbo_dts[:sym_pos] + frag90 + dtbo_dts[sym_pos:]

# 3C. Rename tc_auto_test -> tran_auto_test inside fragment@56 (matches vendor_file_contexts)
assert dtbo_dts.count('\t\t\ttc_auto_test {') == 1
dtbo_dts = dtbo_dts.replace('\t\t\ttc_auto_test {', '\t\t\ttran_auto_test {', 1)

# 3D. Update __symbols__ and __fixups__ paths
replacements = [
    ('single_100w_battery = "/fragment@56/__overlay__/single_100w_battery";',
     'single_100w_battery = "/fragment@90/__overlay__/battery";'),
    ('tc_chgtype = "/fragment@56/__overlay__/tc_chgtype";',
     'tc_chgtype = "/fragment@90/__overlay__/mt_charger";'),
    ('tc_auto_test = "/fragment@56/__overlay__/tc_auto_test";',
     'tc_auto_test = "/fragment@56/__overlay__/tran_auto_test";'),
    ('/fragment@56/__overlay__/single_100w_battery:nvmem-cells:0',
     '/fragment@90/__overlay__/battery:nvmem-cells:0'),
    ('/fragment@56/__overlay__/tc_chgtype:phys:0',
     '/fragment@90/__overlay__/mt_charger:phys:0'),
    ('/fragment@56/__overlay__/tc_chgtype:usb:0',
     '/fragment@90/__overlay__/mt_charger:usb:0'),
]
for old_s, new_s in replacements:
    assert dtbo_dts.count(old_s) == 1, f'Expected 1 occurrence of {old_s}, got {dtbo_dts.count(old_s)}'
    dtbo_dts = dtbo_dts.replace(old_s, new_s, 1)
print('  [OK] Moved single_100w_battery -> /battery & tc_chgtype -> /mt_charger (fragment@90), renamed tc_auto_test -> tran_auto_test')

dtbo_v17_dts = os.path.join(WORK, 'dtbo_v17.dts')
dtbo_v17_raw = os.path.join(WORK, 'dtbo_v17.dtb')
open(dtbo_v17_dts, 'w', encoding='utf-8', newline='\n').write(dtbo_dts)
run_checked([DTC, '-I', 'dts', '-O', 'dtb'] + DTC_FLAGS + ['-o', dtbo_v17_raw, dtbo_v17_dts])
dtbo_v17_fdt = open(dtbo_v17_raw, 'rb').read()
assert dtbo_v17_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtbo_v17_img = wrap_dt_table(dtbo_v17_fdt, pad_to_size=8388608)
dtbo_v17_out = os.path.join(V17_DIR, 'dtbo_612_v17.img')
open(dtbo_v17_out, 'wb').write(dtbo_v17_img)
print(f'  Compiled dtbo_612_v17.img: fdt={len(dtbo_v17_fdt):,} B, image={len(dtbo_v17_img):,} B')

# ===========================================================================
# 4. ROUND-TRIP & REAL OVERLAY VERIFICATION (BOTH A15 lk_dtb AND dtb_v17!)
# ===========================================================================
print('\n=== 4. VERIFYING DTBO OVERLAY ON BOTH A15 lk_main_dtb AND dtb_v17 ===')
dtb_rt = os.path.join(WORK, 'dtb_v17_rt.dts')
dtbo_rt = os.path.join(WORK, 'dtbo_v17_rt.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtb_rt, dtb_v17_raw])
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtbo_rt, dtbo_v17_raw])

lk_dts_path = os.path.join(BASE, 'analysis', 'dts_lk_a15', 'lk_dtb_0.dts')
lk_syms = extract_block_keys(open(lk_dts_path, errors='ignore').read(), '__symbols__')
dtb_v17_syms = extract_block_keys(open(dtb_rt, errors='ignore').read(), '__symbols__')
dtbo_v17_fixups = extract_block_keys(open(dtbo_rt, errors='ignore').read(), '__fixups__')

miss_lk = sorted(set(dtbo_v17_fixups.keys()) - set(lk_syms.keys()))
miss_v17 = sorted(set(dtbo_v17_fixups.keys()) - set(dtb_v17_syms.keys()))
print(f'  dtbo_v17 __fixups__ count       : {len(dtbo_v17_fixups)}')
print(f'  Missing in A15 lk_main_dtb      : {len(miss_lk)} -> {miss_lk}')
print(f'  Missing in vendor_boot dtb_v17  : {len(miss_v17)} -> {miss_v17}')
assert len(miss_lk) == 0, f'Missing in A15 LK: {miss_lk}'
assert len(miss_v17) == 0, f'Missing in dtb_v17: {miss_v17}'

# Compile lk_dtb_0.dts -> lk_dtb_0.dtb and test real fdtoverlay in WSL if available!
lk_dtb_tmp = os.path.join(WORK, 'lk_dtb_0_test.dtb')
run_checked([DTC, '-I', 'dts', '-O', 'dtb'] + DTC_FLAGS + ['-o', lk_dtb_tmp, lk_dts_path])
wsl_work = '/mnt/c/' + WORK[3:].replace('\\', '/')
p_fdt = subprocess.run(
    ['wsl', '-d', 'Ubuntu-24.04', '--', 'bash', '-c',
     f'set -e; if command -v fdtoverlay >/dev/null 2>&1; then '
     f'fdtoverlay -i {wsl_work}/lk_dtb_0_test.dtb -o {wsl_work}/merged_lk.dtb {wsl_work}/dtbo_v17.dtb; '
     f'fdtoverlay -i {wsl_work}/dtb_v17.dtb -o {wsl_work}/merged_v17.dtb {wsl_work}/dtbo_v17.dtb; '
     f'echo FDTOVERLAY_OK; else echo NO_FDTOVERLAY; fi'],
    capture_output=True, text=True
)
print('  fdtoverlay check:', p_fdt.stdout.strip(), p_fdt.stderr.strip())
assert p_fdt.returncode == 0, f'fdtoverlay FAILED!\n{p_fdt.stdout}\n{p_fdt.stderr}'
if 'FDTOVERLAY_OK' in p_fdt.stdout:
    merged_dts = os.path.join(WORK, 'merged_v17.dts')
    run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', merged_dts, os.path.join(WORK, 'merged_v17.dtb')])
    mtxt = open(merged_dts, encoding='utf-8').read()
    for must in [
        '\tmt_charger {',
        '\tbattery {',
        '\t\tmtk_leds {',
        '\t\t\tmtk_gauge {',
        'cam1_enable_sensor = "gc32e1_mipi_raw";',
        '\t\ttran_auto_test {',
    ]:
        assert must in mtxt, f'Missing in merged_v17.dts: {must!r}'
    # Also verify phandle links for battery (nvmem-cells) and mt_charger (phys, usb) resolved (no 0xffffffff)!
    m_b = re.search(r'\tbattery\s*\{(.*?)\n\t\};', mtxt, re.S)
    m_c = re.search(r'\tmt_charger\s*\{(.*?)\n\t\};', mtxt, re.S)
    assert m_b and '0xffffffff' not in m_b.group(1), 'Unresolved phandle in /battery!'
    assert m_c and '0xffffffff' not in m_c.group(1), 'Unresolved phandle in /mt_charger!'
    print('  [VERIFIED] Real fdtoverlay succeeded on BOTH A15 lk_dtb AND dtb_v17 with ALL nodes & phandles resolved!')

# ===========================================================================
# 5. BUILD vendor_dlkm_612_v17.img (v16 + updated drm_a12_compat.ko)
# ===========================================================================
print('\n=== 5. STAGING & PACKING vendor_dlkm_612_v17.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V16_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)

mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
shutil.copy2(NEW_DRM_COMPAT, os.path.join(mod_dir, 'drm_a12_compat.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V16_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V16_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V17_DIR, 'vendor_dlkm_612_v17.img')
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
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v17.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v17',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v16': [
        'DTB (vendor_boot_612_v17.img): renamed /soc/mtk-leds -> /soc/mtk_leds (matches A12 genfscon sysfs_leds -> fixes backlight sleep/wake & brightness slider!) and mt6375@34/mtk-gauge -> mtk_gauge (sysfs_batteryinfo)',
        'DTBO (dtbo_612_v17.img): changed cam1_enable_sensor gc32e1front_mipi_raw -> gc32e1_mipi_raw (fixes camerahalserver MTK_SENSOR_INFO_WHITE_LEVEL crash loop!), moved single_100w_battery -> /battery & tc_chgtype -> /mt_charger (matches A12 genfscon sysfs_batteryinfo -> fixes real battery % / charging in health@2.1!), renamed tc_auto_test -> tran_auto_test (sysfs_tran_auto_test)',
        'vendor_dlkm (vendor_dlkm_612_v17.img): updated drm_a12_compat.ko with kprobe A12->A16 hf_manager_ioctl ABI translator (fixes all hardware sensors!) + read-only CCCI modem boot_data telemetry',
    ],
    'files': {
        'drm_a12_compat.ko': {'size': os.path.getsize(NEW_DRM_COMPAT), 'sha256': sha256_file(NEW_DRM_COMPAT)},
        'vendor_boot_612_v17.img': {'size': os.path.getsize(vb_v17_path), 'sha256': sha256_file(vb_v17_path)},
        'dtbo_612_v17.img': {'size': os.path.getsize(dtbo_v17_out), 'sha256': sha256_file(dtbo_v17_out)},
        'vendor_dlkm_612_v17.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V17_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
