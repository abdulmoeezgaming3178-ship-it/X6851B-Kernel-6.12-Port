#!/usr/bin/env python3
"""
Phase 1 v3 Builder — Fixes A15 LK `[VCP] Invalid size from dts sram_size=0, resv_dram_size=0`
and ALL other A15 underscore vs A16 hyphen DTB property renames read by A15 lk_a before jumping to Linux 6.12.

Root cause from v2 expdb.bin (@ tail+0x3f5509):
  dtbo_612_v2.img PASSED both Pass 1 (lk_main_dtb) and Pass 2 (vendor_boot/dtb)!
  CCCI and GPUEB loaded cleanly!
  Then A15 lk_a's VCP loader panicked because A16 renamed DTB properties from camelCase/underscores to hyphens:
    - vcp@1ec00000 : vcp_sramSize / vcp_dramSize / core_nums  -> vcp-sram-size / vcp-dram-size / core-nums
    - scp@1c700000 : scp_sramSize / core_nums                 -> scp-sram-size / core-nums
    - sspm@1c340000: sspm_res_ram_start / sspm_res_ram_size   -> sspm-res-ram-start / sspm-res-ram-size
    - chosen       : kaslr-seed (dropped in A16)
    - dfd-mcu / lastbus / monitor1..3: underscore -> hyphen renames

Fix:
  Inject A15's exact LK-read properties ALONGSIDE A16's hyphenated properties in dtb_v3 (both coexist
  harmlessly in Device Tree: A15 lk_a reads the underscore names, Linux 6.12 reads the hyphenated names!).
"""
import os, re, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
DTC = os.path.join(TOOLS, 'dtc.exe')
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V1_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v1')
V2_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v2')
V3_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v3')
WORK = os.path.join(V3_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

def run_checked(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'Failed ({p.returncode}): {cmd}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p.stdout + '\n' + p.stderr

def wrap_dt_table(fdt_bytes):
    hdr = struct.pack('>8I', 0xd7b7ab1e, 64 + len(fdt_bytes), 32, 32, 1, 32, 2048, 0)
    ent = struct.pack('>8I', len(fdt_bytes), 64, 0, 0, 0, 0, 0, 0)
    return hdr + ent + fdt_bytes

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024*1024)
            if not b: break
            h.update(b)
    return h.hexdigest()

def extract_block_keys(dts_txt, block_name):
    m = re.search(rf'\b{block_name}\s*\{{(.*?)\n\t\}};', dts_txt, re.S)
    if not m: return {}
    keys = {}
    for line in m.group(1).splitlines():
        km = re.match(r'\s*([A-Za-z0-9_,.-]+)\s*=\s*"([^"]+)"', line)
        if km:
            keys[km.group(1)] = km.group(2)
    return keys

def add_props_after_anchor(dts, anchor_regex, extra_lines, label):
    m = re.search(anchor_regex, dts, re.M)
    assert m, f'Anchor not found for {label}: {anchor_regex}'
    insert = '\n' + '\n'.join(extra_lines)
    new_dts = dts[:m.end()] + insert + dts[m.end():]
    print(f'  [OK] {label}: injected {len(extra_lines)} LK compat properties')
    return new_dts

print('=== 1. PATCHING dtb_v2.dts -> dtb_v3.dts WITH A15 LK COMPAT PROPERTIES ===')
dts = open(os.path.join(V2_DIR, '_work', 'dtb_v2.dts'), encoding='utf-8').read()

# 1. vcp@1ec00000: add vcp_sramSize, vcp_dramSize, core_nums
dts = add_props_after_anchor(
    dts,
    r'^(\t\t\tvcp-dram-size\s*=\s*<0x800000>;)$',
    [
        '\t\t\tvcp_sramSize = <0x40000>;',
        '\t\t\tvcp_dramSize = <0x800000>;',
        '\t\t\tcore_nums = <0x01>;',
    ],
    'vcp@1ec00000'
)

# 2. scp@1c700000: add scp_sramSize, core_nums
dts = add_props_after_anchor(
    dts,
    r'^(\t\t\tscp-dram-size\s*=\s*<0x100000>;)$',
    [
        '\t\t\tscp_sramSize = <0x100000>;',
        '\t\t\tcore_nums = <0x01>;',
    ],
    'scp@1c700000'
)

# 3. sspm@1c340000: add sspm_res_ram_start, sspm_res_ram_size
dts = add_props_after_anchor(
    dts,
    r'^(\t\tsspm-res-ram-size\s*=\s*<0x110000>;)$',
    [
        '\t\tsspm_res_ram_start = <0x00>;',
        '\t\tsspm_res_ram_size = <0x110000>;',
    ],
    'sspm@1c340000'
)

# 4. chosen: add kaslr-seed
dts = add_props_after_anchor(
    dts,
    r'^(\tchosen\s*\{\n\t\tmkp,policy\s*=\s*<0x1fff5>;)$',
    [
        '\t\tkaslr-seed = <0x00 0x00>;',
    ],
    'chosen/kaslr-seed'
)

# 5. dfd-mcu@c530000: add underscore aliases for LK dfd_mcu_init
dts = add_props_after_anchor(
    dts,
    r'^(\t\t\tdfd-disable-efuse\s*=\s*<0xffffffff 0xffffffff>;)$',
    [
        '\t\t\thw_version = <0x1e>;',
        '\t\t\tsw_version = <0x01>;',
        '\t\t\tdfd_timeout = <0x190>;',
        '\t\t\tbuf_length = <0x280000>;',
        '\t\t\tbuf_addr_align = <0x1000000>;',
        '\t\t\tnr_max_core = <0x08>;',
        '\t\t\tnr_big_core = <0x02>;',
        '\t\t\tnr_rs_entry_little = <0x06>;',
        '\t\t\tnr_rs_entry_big = <0x02>;',
        '\t\t\tnr_header_row = <0x00>;',
        '\t\t\tchip_id_offset = <0x18>;',
        '\t\t\tcheck_pattern_offset = <0x00>;',
        '\t\t\tdfd_disable_efuse = <0xffffffff 0xffffffff>;',
    ],
    'dfd-mcu@c530000'
)

# 6. lastbus: add underscore aliases for LK get_lastbus_setting_from_fdt
dts = add_props_after_anchor(
    dts,
    r'^(\t\ttimeout-type\s*=\s*<0x00>;)$',
    [
        '\t\tsw_version = <0x01>;',
        '\t\ttimeout_ms = <0xc8>;',
        '\t\ttimeout_type = <0x00>;',
    ],
    'lastbus'
)

# Also add underscore aliases inside lastbus/monitors/monitor{1,2,3}
def patch_monitor_block(m):
    blk = m.group(0)
    adds = []
    for h_name, u_name in [
        ('monitor-name', 'monitor_name'),
        ('num-ports', 'num_ports'),
        ('idle-masks', 'idle_masks'),
        ('bus-freq-mhz', 'bus_freq_mhz'),
    ]:
        pm = re.search(rf'^(\t+){h_name}\s*=\s*(.+;)$', blk, re.M)
        if pm and (u_name + ' =') not in blk:
            adds.append(f'{pm.group(1)}{u_name} = {pm.group(2)}')
    if adds:
        blk = re.sub(r'(\n\t+\};)$', '\n' + '\n'.join(adds) + r'\1', blk)
    return blk

dts, mon_cnt = re.subn(r'\t+monitor[123]\s*\{[^}]*\};', patch_monitor_block, dts, flags=re.S)
print(f'  [OK] lastbus monitors: patched {mon_cnt} monitor blocks')

dtb_v3_dts = os.path.join(WORK, 'dtb_v3.dts')
dtb_v3_raw = os.path.join(WORK, 'dtb_v3.dtb')
open(dtb_v3_dts, 'w', encoding='utf-8', newline='\n').write(dts)
run_checked([
    DTC, '-I', 'dts', '-O', 'dtb',
    '-Wno-unit_address_vs_reg', '-Wno-simple_bus_reg', '-Wno-graph_child_address',
    '-Wno-pwms_property', '-Wno-avoid_unnecessary_addr_size', '-Wno-alias_paths',
    '-Wno-unique_unit_address',
    '-o', dtb_v3_raw, dtb_v3_dts
])
dtb_v3_fdt = open(dtb_v3_raw, 'rb').read()
assert dtb_v3_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtb_v3_wrapped = wrap_dt_table(dtb_v3_fdt)
print(f'  Compiled dtb_v3.dtb: raw={len(dtb_v3_fdt):,} B, wrapped={len(dtb_v3_wrapped):,} B')

# Verify round-trip decompile & all 59 dtbo_v2 __fixups__ exist in dtb_v3!
dtb_rt = os.path.join(WORK, 'dtb_v3_roundtrip.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtb_rt, dtb_v3_raw])
dtb_rt_txt = open(dtb_rt, errors='ignore').read()
for must in ['vcp_sramSize = <0x40000>;', 'vcp_dramSize = <0x800000>;', 'scp_sramSize = <0x100000>;', 'sspm_res_ram_size = <0x110000>;', 'kaslr-seed = <0x00 0x00>;']:
    assert must in dtb_rt_txt, f'Missing in roundtrip dtb_v3: {must}'
dtb_v3_syms = extract_block_keys(dtb_rt_txt, '__symbols__')
dtbo_v2_fixups = extract_block_keys(open(os.path.join(V2_DIR, '_work', 'dtbo_v2_roundtrip.dts'), errors='ignore').read(), '__fixups__')
miss = sorted(set(dtbo_v2_fixups.keys()) - set(dtb_v3_syms.keys()))
assert len(miss) == 0, f'Missing fixups in dtb_v3: {miss}'
print(f'  [VERIFIED] dtb_v3 round-trip OK, 0 missing DTBO fixups (all 59 resolve!), all LK compat props present!')

# ===========================================================================
# 2. BUILD vendor_boot_612_v3.img
# ===========================================================================
print('\n=== 2. BUILDING vendor_boot_612_v3.img ===')
lz4_bytes = open(os.path.join(V1_DIR, '_work', 'vendor_boot', 'vendor_ramdisk_612.lz4'), 'rb').read()
a15_vb_raw = open(os.path.join(BASE, 'stock_a15', 'vendor_boot.img'), 'rb').read(2128)
magic, h_ver, page_size, k_addr, r_addr, _ = struct.unpack_from('<8sIIIII', a15_vb_raw, 0)
tags_addr = struct.unpack_from('<I', a15_vb_raw, 28 + 2048)[0]
name_16 = a15_vb_raw[28+2052:28+2068]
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
header = struct.pack('<8sIIIII2048sI16sIIQIIII',
    b'VNDRBOOT', 4, page_size, k_addr, r_addr, len(lz4_bytes),
    cmdline_padded, tags_addr, name_16, 2128,
    len(dtb_v3_wrapped), dtb_addr, len(rt_entry), 1, 108, len(bootconfig_bytes)
)
def pad_page(b):
    rem = len(b) % page_size
    return b if rem == 0 else b + b'\x00' * (page_size - rem)

vb_v3_bytes = pad_page(header) + pad_page(lz4_bytes) + pad_page(dtb_v3_wrapped) + pad_page(rt_entry) + pad_page(bootconfig_bytes)
vb_v3_out = os.path.join(V3_DIR, 'vendor_boot_612_v3.img')
open(vb_v3_out, 'wb').write(vb_v3_bytes)

# Verify with magiskboot unpack
vdir = os.path.join(WORK, 'verify_vb_v3')
if os.path.exists(vdir): shutil.rmtree(vdir)
os.makedirs(vdir)
shutil.copy2(vb_v3_out, os.path.join(vdir, 'vendor_boot.img'))
vout = run_checked([MAGISKBOOT, 'unpack', '-h', 'vendor_boot.img'], cwd=vdir)
print('  VERIFY vendor_boot_612_v3.img:\n' + '\n'.join('    ' + l for l in vout.strip().splitlines()))

# Copy unchanged boot, dtbo, vendor_dlkm from v2
shutil.copy2(os.path.join(V2_DIR, 'boot_612_v2.img'), os.path.join(V3_DIR, 'boot_612_v3.img'))
shutil.copy2(os.path.join(V2_DIR, 'dtbo_612_v2.img'), os.path.join(V3_DIR, 'dtbo_612_v3.img'))
shutil.copy2(os.path.join(V2_DIR, 'vendor_dlkm_612_v2.img'), os.path.join(V3_DIR, 'vendor_dlkm_612_v3.img'))

manifest = {
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'phase': 'Phase 1 v3 — Added A15 LK DTB compat properties (VCP, SCP, SSPM, DFD, lastbus, chosen)',
    'kernel_version': '6.12.38-android16-5-gb575a0b6e647-ab14355190-4k',
    'vendor_dlkm_resize_bytes': os.path.getsize(os.path.join(V3_DIR, 'vendor_dlkm_612_v3.img')),
    'files': []
}
with open(os.path.join(V3_DIR, 'SHA256SUMS.txt'), 'w') as sf:
    for fn in ['boot_612_v3.img', 'vendor_boot_612_v3.img', 'dtbo_612_v3.img', 'vendor_dlkm_612_v3.img']:
        fp = os.path.join(V3_DIR, fn)
        h = sha256_file(fp)
        sz = os.path.getsize(fp)
        sf.write(f'{h}  {fn}\n')
        manifest['files'].append({'name': fn, 'size': sz, 'sha256': h})
open(os.path.join(V3_DIR, 'build_manifest.json'), 'w').write(json.dumps(manifest, indent=2))

print('\n================ PHASE 1 v3 BUILD COMPLETE ================')
for f in manifest['files']:
    print(f"  {f['name']:28s} {f['size']:>12,} bytes  sha256={f['sha256'][:16]}...")
