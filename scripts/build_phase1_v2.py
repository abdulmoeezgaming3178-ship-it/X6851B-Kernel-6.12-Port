#!/usr/bin/env python3
"""
Phase 1 v2 Builder — Fixes LK `DT overlay fail (-8)` on Infinix X6851B (A15 patched LK + Linux 6.12.38).

Root cause from expdb.bin Block 19:
  A15 lk_a overlays dtbo_a onto its embedded A15 `lk_main_dtb` BEFORE loading boot_a/vendor_boot_a.
  Stock A16 dtbo.img has 5 overlay fragments targeting symbols absent from A15 lk_main_dtb:
    - fragment@1  -> mtkheap_page_svp   (status = "ok")
    - fragment@2  -> mtkheap_page_wfd   (status = "ok")
    - fragment@3  -> mtkheap_region_svp (status = "ok")
    - fragment@4  -> mtkheap_region_wfd (status = "ok")
    - fragment@65 -> battery_manager    (status = "disabled")

Fix:
  1. Pre-apply those exact 5 status changes directly into A16 vendor_boot/dtb (dtb_v2).
  2. Strip ONLY those 5 fragments (and their __fixups__ / __local_fixups__ references) from A16 dtbo (dtbo_v2).
  3. Re-wrap both in exact Android dt_table_header (0xd7b7ab1e).
  4. Verify EVERY __fixups__ symbol in dtbo_v2 exists in BOTH A15 lk_main_dtb AND dtb_v2 (0 missing!).
"""
import os, re, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
DTC = os.path.join(TOOLS, 'dtc.exe')
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V1_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v1')
V2_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v2')
WORK = os.path.join(V2_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

def run_checked(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'Failed ({p.returncode}): {cmd}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p.stdout + '\n' + p.stderr

def wrap_dt_table(fdt_bytes, pad_to_size=0):
    hdr_sz = 32
    ent_sz = 32
    ent_cnt = 1
    ent_off = 32
    page_sz = 2048
    ver = 0
    dt_off = 64
    dt_sz = len(fdt_bytes)
    total_sz = dt_off + dt_sz
    hdr = struct.pack('>8I', 0xd7b7ab1e, total_sz, hdr_sz, ent_sz, ent_cnt, ent_off, page_sz, ver)
    ent = struct.pack('>8I', dt_sz, dt_off, 0, 0, 0, 0, 0, 0)
    out = hdr + ent + fdt_bytes
    if pad_to_size and len(out) < pad_to_size:
        out = out + b'\x00' * (pad_to_size - len(out))
    return out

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

# ===========================================================================
# 1. PATCH A16 dtb_0.dts -> dtb_v2 (bake in the 5 status changes)
# ===========================================================================
print('=== 1. PATCHING A16 DTB (pre-applying 5 status toggles) ===')
dtb_dts = open(os.path.join(BASE, 'analysis', 'dts_stock_a16', 'dtb_0.dts'), encoding='utf-8').read()

for node_name in ['mtkheap-page-svp', 'mtkheap-page-wfd', 'mtkheap-region-svp', 'mtkheap-region-wfd']:
    pat = rf'(\t\t{re.escape(node_name)}\s*\{{[^}}]*?)status\s*=\s*"disabled";'
    new_dts, n = re.subn(pat, r'\1status = "ok";', dtb_dts, count=1, flags=re.S)
    assert n == 1, f'Failed to enable {node_name} in dtb_0.dts!'
    dtb_dts = new_dts
    print(f'  [OK] {node_name}: status = "disabled" -> "ok"')

# Disable /battery-manager (fragment@65 disables MTK stock battery-manager)
bm_pat = r'(\tbattery-manager\s*\{[^}]*?)(\n\t\};)'
m_bm = re.search(bm_pat, dtb_dts, re.S)
assert m_bm, 'battery-manager node not found in dtb_0.dts!'
if 'status =' in m_bm.group(1):
    dtb_dts = re.sub(r'(\tbattery-manager\s*\{[^}]*?)status\s*=\s*"[^"]*";', r'\1status = "disabled";', dtb_dts, count=1, flags=re.S)
else:
    dtb_dts = re.sub(bm_pat, r'\1\n\t\tstatus = "disabled";\2', dtb_dts, count=1, flags=re.S)
print('  [OK] battery-manager: added status = "disabled"')

dtb_v2_dts = os.path.join(WORK, 'dtb_v2.dts')
dtb_v2_raw = os.path.join(WORK, 'dtb_v2.dtb')
open(dtb_v2_dts, 'w', encoding='utf-8', newline='\n').write(dtb_dts)
run_checked([DTC, '-I', 'dts', '-O', 'dtb', '-Wno-unit_address_vs_reg', '-Wno-simple_bus_reg', '-Wno-graph_child_address', '-Wno-pwms_property', '-Wno-avoid_unnecessary_addr_size', '-Wno-alias_paths', '-Wno-unique_unit_address', '-o', dtb_v2_raw, dtb_v2_dts])
dtb_v2_fdt = open(dtb_v2_raw, 'rb').read()
assert dtb_v2_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtb_v2_wrapped = wrap_dt_table(dtb_v2_fdt)
print(f'  Compiled dtb_v2.dtb: raw={len(dtb_v2_fdt):,} B, wrapped={len(dtb_v2_wrapped):,} B')

# ===========================================================================
# 2. PATCH A16 dtbo_0.dts -> dtbo_612_v2.img (strip the 5 fragments cleanly)
# ===========================================================================
print('\n=== 2. PATCHING A16 DTBO (removing 5 LK-incompatible fragments) ===')
dtbo_dts = open(os.path.join(BASE, 'analysis', 'dts_stock_a16', 'dtbo_0.dts'), encoding='utf-8').read()

DROP_FRAGS = ['fragment@1', 'fragment@2', 'fragment@3', 'fragment@4', 'fragment@65']
DROP_FIXUPS = ['mtkheap_page_svp', 'mtkheap_page_wfd', 'mtkheap_region_svp', 'mtkheap_region_wfd', 'battery_manager']

for frag in DROP_FRAGS:
    # Remove top-level fragment block (tab-indented at level 1)
    pat = rf'\n\t{re.escape(frag)}\s*\{{.*?\n\t\}};\n'
    new_txt, n = re.subn(pat, '\n', dtbo_dts, count=1, flags=re.S)
    assert n == 1, f'Failed to remove {frag} from dtbo_0.dts!'
    dtbo_dts = new_txt
    print(f'  [OK] Removed {frag}')

# Remove those 5 entries from __fixups__
for sym in DROP_FIXUPS:
    pat = rf'\n\t\t{re.escape(sym)}\s*=\s*"[^"]*";'
    new_txt, n = re.subn(pat, '', dtbo_dts, count=1)
    assert n == 1, f'Failed to remove __fixups__ entry {sym}!'
    dtbo_dts = new_txt
    print(f'  [OK] Removed __fixups__/{sym}')

# Check & remove any references to dropped fragments inside __local_fixups__
lf_m = re.search(r'(\t__local_fixups__\s*\{.*?\n\t\};)', dtbo_dts, re.S)
if lf_m:
    lf_blk = lf_m.group(1)
    for frag in DROP_FRAGS:
        # Remove nested block like "\t\tfragment@65 {\n...\n\t\t};"
        fpat = rf'\n\t\t{re.escape(frag)}\s*\{{.*?\n\t\t\}};'
        lf_new, n = re.subn(fpat, '', lf_blk, flags=re.S)
        if n > 0:
            print(f'  [OK] Removed __local_fixups__/{frag} ({n} block)')
            lf_blk = lf_new
    dtbo_dts = dtbo_dts[:lf_m.start()] + lf_blk + dtbo_dts[lf_m.end():]

# Double-check no stray references to dropped fragments remain anywhere in dtbo_dts!
for frag in DROP_FRAGS:
    # match exact fragment name followed by non-digit (avoid fragment@1 matching fragment@10!)
    stray = re.findall(rf'{re.escape(frag)}(?![0-9])', dtbo_dts)
    assert not stray, f'Stray reference to {frag} left in dtbo_dts: {stray}'

dtbo_v2_dts = os.path.join(WORK, 'dtbo_v2.dts')
dtbo_v2_raw = os.path.join(WORK, 'dtbo_v2.dtb')
open(dtbo_v2_dts, 'w', encoding='utf-8', newline='\n').write(dtbo_dts)
run_checked([DTC, '-I', 'dts', '-O', 'dtb', '-Wno-unit_address_vs_reg', '-Wno-simple_bus_reg', '-Wno-graph_child_address', '-Wno-pwms_property', '-Wno-avoid_unnecessary_addr_size', '-Wno-alias_paths', '-Wno-unique_unit_address', '-o', dtbo_v2_raw, dtbo_v2_dts])
dtbo_v2_fdt = open(dtbo_v2_raw, 'rb').read()
assert dtbo_v2_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtbo_v2_img = wrap_dt_table(dtbo_v2_fdt, pad_to_size=8388608)
dtbo_v2_out = os.path.join(V2_DIR, 'dtbo_612_v2.img')
open(dtbo_v2_out, 'wb').write(dtbo_v2_img)
print(f'  -> Built {dtbo_v2_out} (fdt={len(dtbo_v2_fdt):,} B, image={len(dtbo_v2_img):,} B)')

# ===========================================================================
# 3. SIMULATE ufdt_overlay_do_fixups() ON BOTH A15 lk_main_dtb AND dtb_v2!
# ===========================================================================
print('\n=== 3. VERIFYING DTBO OVERLAY COMPATIBILITY (ROUND-TRIP DECOMPILE) ===')
dtbo_rt = os.path.join(WORK, 'dtbo_v2_roundtrip.dts')
dtb_rt = os.path.join(WORK, 'dtb_v2_roundtrip.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtbo_rt, dtbo_v2_raw])
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtb_rt, dtb_v2_raw])

lk_syms = extract_block_keys(open(os.path.join(BASE, 'analysis', 'dts_lk_a15', 'lk_dtb_0.dts'), errors='ignore').read(), '__symbols__')
dtb_v2_syms = extract_block_keys(open(dtb_rt, errors='ignore').read(), '__symbols__')
dtbo_v2_fixups = extract_block_keys(open(dtbo_rt, errors='ignore').read(), '__fixups__')

miss_lk = sorted(set(dtbo_v2_fixups.keys()) - set(lk_syms.keys()))
miss_v2 = sorted(set(dtbo_v2_fixups.keys()) - set(dtb_v2_syms.keys()))
print(f'  dtbo_v2 __fixups__ count       : {len(dtbo_v2_fixups)}')
print(f'  Missing in A15 lk_main_dtb     : {len(miss_lk)} -> {miss_lk}')
print(f'  Missing in vendor_boot dtb_v2  : {len(miss_v2)} -> {miss_v2}')
assert len(miss_lk) == 0, f'STILL MISSING IN A15 LK: {miss_lk}'
assert len(miss_v2) == 0, f'STILL MISSING IN DTB_V2: {miss_v2}'

# Also verify every fixup target path actually exists in dtbo_v2!
dtbo_rt_txt = open(dtbo_rt, errors='ignore').read()
for sym, targets in dtbo_v2_fixups.items():
    for entry in targets.split('\\0'):
        # format: /fragment@X/...:prop:offset
        node_path = entry.split(':')[0]
        frag_m = re.match(r'^/(fragment@\d+)', node_path)
        if frag_m:
            assert re.search(rf'\t{re.escape(frag_m.group(1))}\s*\{{', dtbo_rt_txt), f'Dangling fixup {sym} -> {entry}'
print('  [VERIFIED] 100% of dtbo_v2 __fixups__ resolve cleanly in BOTH A15 lk_main_dtb AND dtb_v2!')

# ===========================================================================
# 4. REBUILD vendor_boot_612_v2.img WITH dtb_v2_wrapped
# ===========================================================================
print('\n=== 4. BUILDING vendor_boot_612_v2.img ===')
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
    len(dtb_v2_wrapped), dtb_addr, len(rt_entry), 1, 108, len(bootconfig_bytes)
)
def pad_page(b):
    rem = len(b) % page_size
    return b if rem == 0 else b + b'\x00' * (page_size - rem)

vb_v2_bytes = pad_page(header) + pad_page(lz4_bytes) + pad_page(dtb_v2_wrapped) + pad_page(rt_entry) + pad_page(bootconfig_bytes)
vb_v2_out = os.path.join(V2_DIR, 'vendor_boot_612_v2.img')
open(vb_v2_out, 'wb').write(vb_v2_bytes)
print(f'  -> Built {vb_v2_out} ({len(vb_v2_bytes):,} bytes)')

# Verify with magiskboot unpack
vdir = os.path.join(WORK, 'verify_vb_v2')
if os.path.exists(vdir): shutil.rmtree(vdir)
os.makedirs(vdir)
shutil.copy2(vb_v2_out, os.path.join(vdir, 'vendor_boot.img'))
vout = run_checked([MAGISKBOOT, 'unpack', '-h', 'vendor_boot.img'], cwd=vdir)
print('  VERIFY vendor_boot_612_v2.img:\n' + '\n'.join('    ' + l for l in vout.strip().splitlines()))

# Copy unchanged boot & vendor_dlkm from v1 so v2 folder is self-contained
shutil.copy2(os.path.join(V1_DIR, 'boot_612_v1.img'), os.path.join(V2_DIR, 'boot_612_v2.img'))
shutil.copy2(os.path.join(V1_DIR, 'vendor_dlkm_612_v1.img'), os.path.join(V2_DIR, 'vendor_dlkm_612_v2.img'))

# Write SHA256SUMS + manifest
manifest = {
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'phase': 'Phase 1 v2 — LK-compatible DTBO (removed 5 missing-in-LK fixups, pre-applied in DTB)',
    'kernel_version': '6.12.38-android16-5-gb575a0b6e647-ab14355190-4k',
    'vendor_dlkm_resize_bytes': os.path.getsize(os.path.join(V2_DIR, 'vendor_dlkm_612_v2.img')),
    'files': []
}
with open(os.path.join(V2_DIR, 'SHA256SUMS.txt'), 'w') as sf:
    for fn in ['boot_612_v2.img', 'vendor_boot_612_v2.img', 'dtbo_612_v2.img', 'vendor_dlkm_612_v2.img']:
        fp = os.path.join(V2_DIR, fn)
        h = sha256_file(fp)
        sz = os.path.getsize(fp)
        sf.write(f'{h}  {fn}\n')
        manifest['files'].append({'name': fn, 'size': sz, 'sha256': h})
open(os.path.join(V2_DIR, 'build_manifest.json'), 'w').write(json.dumps(manifest, indent=2))

print('\n================ PHASE 1 v2 BUILD COMPLETE ================')
for f in manifest['files']:
    print(f"  {f['name']:28s} {f['size']:>12,} bytes  sha256={f['sha256'][:16]}...")
