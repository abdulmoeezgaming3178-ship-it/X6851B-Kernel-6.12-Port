#!/usr/bin/env python3
"""
Phase 1 v5 Builder — Fixes `scp_mboxdev` infinite IRQ storm (`status=0x1000`, CPU0 lockup -> 31s WDT reset)
and proactively aligns `vcp@1ec00000` mailbox slot widths with on-device A15 `scp_a` and `vcp_a` firmwares.

Root cause from v4 expdb_29mb.bin (420 kernel modules loaded cleanly — ALL 1st-stage + 2nd-stage!):
  Linux 6.12.38-android16-5 booted through 100% of first-stage init, mounted /system, /vendor, and
  our merged 339-module vendor_dlkm, brought up display/backlight, UFS, touch, audio, cameras, modem,
  charging, GPUEB, SSPM, and loaded 420 kernel modules!
  Then A15 `scp_a` firmware raised mbox=2 bit 12 (`status=0x1000` = IPI_IN_SCP_READY_1 at off=24, p_idx=12).
  In A16 `dtb`, `scp@1c700000`:
    - `send-table` added `0x38 0x02 0x0a` (10 slots = +5 bits) on mbox=2 BEFORE `0x21`, shifting
      A16 `scp.ko`'s mbox=2 recv pins from p_idx=12 (0x1000) -> p_idx=17 (0x20000)!
    - `send-table` also grew mbox=0 `0x00` from sz 0x09 -> 0x0b (+2 slots), and `recv-table`
      inserted `0x39 0x00 0x0a 0x00` on mbox=0 (shifting `0x24` and `0x0f`).
  Because mtk-mbox ISR did not clear the unmatched bit 0x1000 on mbox=2, CPU0 entered a 150k-lines/sec
  infinite IRQ storm (4.2M printk lines) until Hardware Watchdog Timeout (WDT) reset at t=31.37s!

  Proactive VCP audit also caught the same slot-width drift in `vcp@1ec00000`:
    - A15 `vcp_a` uses `0x03 0x01 0x01` (mbox 1, sz 1) and `0x0e 0x03 0x01` (mbox 3, sz 1)
    - A16 `dtb` grew those two send pins to sz `0x03`, shifting all mbox=1 and mbox=3 recv pins by +1 bit!

Fix:
  1. Align `scp@1c700000` `send-table` & `recv-table` in `dtb_v5` to exact A15 `scp_a` slot/bit positions:
       - mbox 0: `0x00` sz `0x0b` -> `0x09`; drop A16-only `0x39` from `recv-table`
       - mbox 2: drop A16-only `0x38` from `send-table` -> `RECV id=5` lands at EXACT `off=24, p_idx=12 (0x1000)`!
  2. Align `vcp@1ec00000` `send-table` in `dtb_v5` (`0x03 0x01 0x03` -> `0x01`, `0x15 0x03 0x03` -> `0x01`)
     so all `vcp` recv bit positions match A15 `vcp_a` firmware while keeping A16 channel IDs.
  3. Repack `vendor_boot_612_v5.img` with proven v4 ramdisk (`log_store.ko` patched + `modules.softdep` fixed)
     and `dtb_v5`, keeping all A15 firmware partitions (`scp_a`, `vcp_a`, `gpueb_a`, `lk_a`) 100% untouched!
"""
import os, re, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
DTC = os.path.join(TOOLS, 'dtc.exe')
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V2_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v2')
V3_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v3')
V4_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v4')
V5_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v5')
WORK = os.path.join(V5_DIR, '_work')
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
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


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


print('=== 1. PATCHING dtb_v3.dts -> dtb_v5.dts (SCP & VCP A15 MAILBOX ALIGNMENT) ===')
dts = open(os.path.join(V3_DIR, '_work', 'dtb_v3.dts'), encoding='utf-8').read()

# 1A. SCP send-table: mbox0 id=0 sz 0x0b -> 0x09, and drop A16-only 0x38 0x02 0x0a on mbox2
old_scp_send = 'send-table = <0x00 0x00 0x0b 0x0e 0x00 0x01 0x0f 0x00 0x02 0x10 0x00 0x01 0x11 0x01 0x06 0x12 0x01 0x02 0x04 0x02 0x01 0x05 0x02 0x02 0x06 0x02 0x01 0x29 0x02 0x02 0x38 0x02 0x0a 0x21 0x02 0x10 0x03 0x03 0x02 0x1a 0x03 0x09 0x23 0x03 0x02 0x1d 0x03 0x10 0x1f 0x03 0x07>;'
new_scp_send = 'send-table = <0x00 0x00 0x09 0x0e 0x00 0x01 0x0f 0x00 0x02 0x10 0x00 0x01 0x11 0x01 0x06 0x12 0x01 0x02 0x04 0x02 0x01 0x05 0x02 0x02 0x06 0x02 0x01 0x29 0x02 0x02 0x21 0x02 0x10 0x03 0x03 0x02 0x1a 0x03 0x09 0x23 0x03 0x02 0x1d 0x03 0x10 0x1f 0x03 0x07>;'
assert dts.count(old_scp_send) == 1, 'Expected exactly 1 SCP send-table match!'
dts = dts.replace(old_scp_send, new_scp_send, 1)
print('  [OK] scp@1c700000 send-table aligned to A15 scp_a (mbox0 0x00 sz=9; mbox2 dropped 0x38 -> RECV id=5 @ p_idx=12 / 0x1000!)')

# 1B. SCP recv-table: drop A16-only 0x39 0x00 0x0a 0x00 on mbox0
old_scp_recv = 'recv-table = <0x01 0x00 0x02 0x00 0x02 0x00 0x1a 0x00 0x39 0x00 0x0a 0x00 0x24 0x00 0x01 0x00 0x0f 0x00 0x01 0x01 0x14 0x01 0x0a 0x00 0x15 0x01 0x06 0x00 0x16 0x01 0x01 0x00 0x05 0x02 0x01 0x01 0x08 0x02 0x0a 0x00 0x22 0x02 0x10 0x00 0x2a 0x02 0x08 0x00 0x07 0x03 0x02 0x00 0x1c 0x03 0x05 0x00 0x1b 0x03 0x02 0x00 0x23 0x03 0x04 0x01 0x1e 0x03 0x02 0x00 0x20 0x03 0x07 0x00>;'
new_scp_recv = 'recv-table = <0x01 0x00 0x02 0x00 0x02 0x00 0x1a 0x00 0x24 0x00 0x01 0x00 0x0f 0x00 0x01 0x01 0x14 0x01 0x0a 0x00 0x15 0x01 0x06 0x00 0x16 0x01 0x01 0x00 0x05 0x02 0x01 0x01 0x08 0x02 0x0a 0x00 0x22 0x02 0x10 0x00 0x2a 0x02 0x08 0x00 0x07 0x03 0x02 0x00 0x1c 0x03 0x05 0x00 0x1b 0x03 0x02 0x00 0x23 0x03 0x04 0x01 0x1e 0x03 0x02 0x00 0x20 0x03 0x07 0x00>;'
assert dts.count(old_scp_recv) == 1, 'Expected exactly 1 SCP recv-table match!'
dts = dts.replace(old_scp_recv, new_scp_recv, 1)
print('  [OK] scp@1c700000 recv-table aligned to A15 scp_a (mbox0 dropped A16-only 0x39)')

# 1C. VCP send-table: restore A15 slot widths for mbox1 id=0x03 (sz 3 -> 1) and mbox3 id=0x15 (sz 3 -> 1)
old_vcp_send = 'send-table = <0x00 0x00 0x12 0x02 0x01 0x02 0x03 0x01 0x03 0x10 0x02 0x12 0x12 0x02 0x04 0x14 0x03 0x02 0x15 0x03 0x03 0x16 0x03 0x06 0x17 0x03 0x02 0x1c 0x04 0x04>;'
new_vcp_send = 'send-table = <0x00 0x00 0x12 0x02 0x01 0x02 0x03 0x01 0x01 0x10 0x02 0x12 0x12 0x02 0x04 0x14 0x03 0x02 0x15 0x03 0x01 0x16 0x03 0x06 0x17 0x03 0x02 0x1c 0x04 0x04>;'
assert dts.count(old_vcp_send) == 1, 'Expected exactly 1 VCP send-table match!'
dts = dts.replace(old_vcp_send, new_vcp_send, 1)
print('  [OK] vcp@1ec00000 send-table aligned to A15 vcp_a slot widths (mbox1 & mbox3 sz 3 -> 1)')

dtb_v5_dts = os.path.join(WORK, 'dtb_v5.dts')
dtb_v5_raw = os.path.join(WORK, 'dtb_v5.dtb')
open(dtb_v5_dts, 'w', encoding='utf-8', newline='\n').write(dts)
run_checked([
    DTC, '-I', 'dts', '-O', 'dtb',
    '-Wno-unit_address_vs_reg', '-Wno-simple_bus_reg', '-Wno-graph_child_address',
    '-Wno-pwms_property', '-Wno-avoid_unnecessary_addr_size', '-Wno-alias_paths',
    '-Wno-unique_unit_address',
    '-o', dtb_v5_raw, dtb_v5_dts
])
dtb_v5_fdt = open(dtb_v5_raw, 'rb').read()
assert dtb_v5_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtb_v5_wrapped = wrap_dt_table(dtb_v5_fdt)
print(f'  Compiled dtb_v5.dtb: raw={len(dtb_v5_fdt):,} B, wrapped={len(dtb_v5_wrapped):,} B')

# Verify round-trip decompile & all 59 dtbo_v2 __fixups__ exist in dtb_v5!
dtb_rt = os.path.join(WORK, 'dtb_v5_roundtrip.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtb_rt, dtb_v5_raw])
dtb_rt_txt = open(dtb_rt, errors='ignore').read()
for must in [new_scp_send, new_scp_recv, new_vcp_send, 'vcp_sramSize = <0x40000>;', 'scp_sramSize = <0x100000>;', 'kaslr-seed = <0x00 0x00>;']:
    assert must in dtb_rt_txt, f'Missing in roundtrip dtb_v5: {must[:80]}'
dtb_v5_syms = extract_block_keys(dtb_rt_txt, '__symbols__')
dtbo_v2_fixups = extract_block_keys(open(os.path.join(V2_DIR, '_work', 'dtbo_v2_roundtrip.dts'), errors='ignore').read(), '__fixups__')
miss = sorted(set(dtbo_v2_fixups.keys()) - set(dtb_v5_syms.keys()))
assert len(miss) == 0, f'Missing fixups in dtb_v5: {miss}'
print('  [VERIFIED] dtb_v5 round-trip OK, 0 missing DTBO fixups (all 59 resolve!), SCP/VCP tables & LK props verified!')

print('\n=== 2. PACKING vendor_boot_612_v5.img (v4 ramdisk + v5 DTB) ===')
lz4_bytes = open(os.path.join(V4_DIR, '_work', 'vendor_ramdisk_612_v4.lz4'), 'rb').read()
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
    len(dtb_v5_wrapped), dtb_addr, len(rt_entry), 1, 108, len(bootconfig_bytes)
)


def pad_page(b):
    rem = len(b) % page_size
    return b if rem == 0 else b + b'\x00' * (page_size - rem)


vb_v5_bytes = pad_page(header) + pad_page(lz4_bytes) + pad_page(dtb_v5_wrapped) + pad_page(rt_entry) + pad_page(bootconfig_bytes)
vb_v5_out = os.path.join(V5_DIR, 'vendor_boot_612_v5.img')
open(vb_v5_out, 'wb').write(vb_v5_bytes)

# Verify with magiskboot unpack
vdir = os.path.join(WORK, 'verify_vb_v5')
if os.path.exists(vdir):
    shutil.rmtree(vdir)
os.makedirs(vdir)
shutil.copy2(vb_v5_out, os.path.join(vdir, 'vendor_boot.img'))
vout = run_checked([MAGISKBOOT, 'unpack', '-h', 'vendor_boot.img'], cwd=vdir)
print('  VERIFY vendor_boot_612_v5.img:\n' + '\n'.join('    ' + l for l in vout.strip().splitlines()))
assert open(os.path.join(vdir, 'dtb'), 'rb').read() == dtb_v5_wrapped

# Copy unchanged boot, dtbo, vendor_dlkm from v4
shutil.copy2(os.path.join(V4_DIR, 'boot_612_v4.img'), os.path.join(V5_DIR, 'boot_612_v5.img'))
shutil.copy2(os.path.join(V4_DIR, 'dtbo_612_v4.img'), os.path.join(V5_DIR, 'dtbo_612_v5.img'))
shutil.copy2(os.path.join(V4_DIR, 'vendor_dlkm_612_v4.img'), os.path.join(V5_DIR, 'vendor_dlkm_612_v5.img'))

manifest = {
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'phase': 'Phase 1 v5 — Aligned SCP & VCP DT mailbox tables with on-device A15 scp_a & vcp_a firmwares',
    'kernel_version': '6.12.38-android16-5-gb575a0b6e647-ab14355190-4k',
    'vendor_dlkm_resize_bytes': os.path.getsize(os.path.join(V5_DIR, 'vendor_dlkm_612_v5.img')),
    'files': []
}
with open(os.path.join(V5_DIR, 'SHA256SUMS.txt'), 'w') as sf:
    for fn in ['boot_612_v5.img', 'vendor_boot_612_v5.img', 'dtbo_612_v5.img', 'vendor_dlkm_612_v5.img']:
        fp = os.path.join(V5_DIR, fn)
        h = sha256_file(fp)
        sz = os.path.getsize(fp)
        sf.write(f'{h}  {fn}\n')
        manifest['files'].append({'name': fn, 'size': sz, 'sha256': h})
open(os.path.join(V5_DIR, 'build_manifest.json'), 'w').write(json.dumps(manifest, indent=2))

print('\n================ PHASE 1 v5 BUILD COMPLETE ================')
for f in manifest['files']:
    print(f"  {f['name']:28s} {f['size']:>12,} bytes  sha256={f['sha256'][:16]}...")
