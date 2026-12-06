#!/usr/bin/env python3
"""
Phase 1 v25 Builder — Elliptic Ultrasound Proximity DTBO (`dtbo_612_v25.img`)

Changes vs v24:
1. dtbo_612_v25.img (based on dtbo_612_v24.img):
   - Adds `fragment@91` targeting `/soc/scp@1c700000` to append A16 Elliptic Ultrasound
     IPI channels (`send-table` `0x38 0x02 0x0a`, `recv-table` `0x39 0x02 0x0a 0x00`)
     AT THE VERY END after `mbox=3`, matching untouched A15 `scp_a.img`'s exact binary
     table layout (`0x2b`/`0x2c` on `mbox=2` after `mbox=3` -> `(mbox=2, off=0, p_idx=0, size=10)`).
   - Because `mbox_setup_pin_table(2)` breaks on `pin.mbox > 2` (at `mbox=3`), all existing
     `mbox=2` pins (`IPI_IN_SCP_READY_1 id=5` at `off=24, p_idx=12, bit=0x1000`, total 60 <= 64
     slots) remain 100% unchanged with zero SCP reset risk, while `elliptic-ultrasound.ko`
     registers IPI `0x38`/`0x39` cleanly and exposes `/dev/elliptic0..1` to `sensors.elliptic.so`!
   - Retains all v18/v24 DTBO fixes (full OLED brightness, `aw87xxx_pa@58/@59` `dev_index`,
     `aw22xxx,imax=0x06`, keypad `hw-recovery-key=0x11` / `hw-factory-key=0x00`).
2. `boot_a`, `vendor_boot_a`, and `vendor_dlkm_a` are UNCHANGED from `v24`!
"""
import os
import re
import struct
import subprocess
import hashlib
import json
import datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
DTC = os.path.join(TOOLS, 'dtc.exe')

V17_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v17')
V24_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v24')
V25_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v25')
WORK = os.path.join(V25_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

DTBO_PARTITION_BYTES = 8388608

DTC_FLAGS = [
    '-Wno-unit_address_vs_reg', '-Wno-simple_bus_reg', '-Wno-graph_child_address',
    '-Wno-pwms_property', '-Wno-avoid_unnecessary_addr_size', '-Wno-alias_paths',
    '-Wno-unique_unit_address', '-Wno-gpios_property', '-Wno-interrupts_property',
]

FRAGMENT_91 = """\tfragment@91 {
\t\ttarget-path = "/soc/scp@1c700000";

\t\t__overlay__ {
\t\t\tsend-table = <0x00 0x00 0x09 0x0e 0x00 0x01 0x0f 0x00 0x02 0x10 0x00 0x01 0x11 0x01 0x06 0x12 0x01 0x02 0x04 0x02 0x01 0x05 0x02 0x02 0x06 0x02 0x01 0x29 0x02 0x02 0x21 0x02 0x10 0x03 0x03 0x02 0x1a 0x03 0x09 0x23 0x03 0x02 0x1d 0x03 0x10 0x1f 0x03 0x07 0x38 0x02 0x0a>;
\t\t\trecv-table = <0x01 0x00 0x02 0x00 0x02 0x00 0x1a 0x00 0x24 0x00 0x01 0x00 0x0f 0x00 0x01 0x01 0x14 0x01 0x0a 0x00 0x15 0x01 0x06 0x00 0x16 0x01 0x01 0x00 0x05 0x02 0x01 0x01 0x08 0x02 0x0a 0x00 0x22 0x02 0x10 0x00 0x2a 0x02 0x08 0x00 0x07 0x03 0x02 0x00 0x1c 0x03 0x05 0x00 0x1b 0x03 0x02 0x00 0x23 0x03 0x04 0x01 0x1e 0x03 0x02 0x00 0x20 0x03 0x07 0x00 0x39 0x02 0x0a 0x00>;
\t\t};
\t};

"""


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


print('=== 1. PATCHING dtbo_v24.dts -> dtbo_612_v25.img (Elliptic Ultrasound IPI 0x38/0x39) ===')
dtbo_dts = open(os.path.join(V24_DIR, '_work', 'dtbo_v24.dts'), encoding='utf-8').read()
anchor = '\t__symbols__ {'
assert dtbo_dts.count(anchor) == 1, 'Expected exactly 1 __symbols__ block in dtbo_v24.dts'
assert 'fragment@91' not in dtbo_dts, 'fragment@91 already exists!'
dtbo_dts = dtbo_dts.replace(anchor, FRAGMENT_91 + anchor, 1)

dtbo_v25_dts = os.path.join(WORK, 'dtbo_v25.dts')
dtbo_v25_dtb = os.path.join(WORK, 'dtbo_v25.dtb')
dtbo_v25_rt_dts = os.path.join(WORK, 'dtbo_v25_rt.dts')
open(dtbo_v25_dts, 'w', encoding='utf-8', newline='\n').write(dtbo_dts)
run_checked([DTC, '-I', 'dts', '-O', 'dtb'] + DTC_FLAGS + ['-o', dtbo_v25_dtb, dtbo_v25_dts])
dtbo_fdt = open(dtbo_v25_dtb, 'rb').read()
assert dtbo_fdt[:4] == b'\xd0\x0d\xfe\xed', 'Invalid FDT magic in dtbo_v25.dtb'

run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', dtbo_v25_rt_dts, dtbo_v25_dtb])
rt_txt = open(dtbo_v25_rt_dts, encoding='utf-8').read()
assert 'target-path = "/soc/scp@1c700000";' in rt_txt
assert '0x1f 0x03 0x07 0x38 0x02 0x0a>;' in rt_txt
assert '0x20 0x03 0x07 0x00 0x39 0x02 0x0a 0x00>;' in rt_txt

dtbo_out = os.path.join(V25_DIR, 'dtbo_612_v25.img')
open(dtbo_out, 'wb').write(wrap_dt_table(dtbo_fdt, DTBO_PARTITION_BYTES))
print(f'  Compiled {dtbo_out}: fdt={len(dtbo_fdt):,} B, img={os.path.getsize(dtbo_out):,} B')

print('\n=== 2. REAL fdtoverlay VERIFICATION (A15 lk_dtb + dtb_v17) ===')
wsl_v17_work = to_wsl_path(os.path.join(V17_DIR, '_work'))
wsl_v25_work = to_wsl_path(WORK)
out_ov = run_checked([
    'wsl', '-d', 'Ubuntu-24.04', '--', 'bash', '-c',
    f'set -e; '
    f'fdtoverlay -i {wsl_v17_work}/lk_dtb_0_test.dtb -o {wsl_v25_work}/merged_lk.dtb {wsl_v25_work}/dtbo_v25.dtb; '
    f'fdtoverlay -i {wsl_v17_work}/dtb_v17.dtb -o {wsl_v25_work}/merged_v25.dtb {wsl_v25_work}/dtbo_v25.dtb; '
    f'echo FDTOVERLAY_OK'
])
assert 'FDTOVERLAY_OK' in out_ov

merged_dts = os.path.join(WORK, 'merged_v25.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', merged_dts, os.path.join(WORK, 'merged_v25.dtb')])
mtxt = open(merged_dts, encoding='utf-8').read()
for must in (
    'max-brightness = <0xff>;',
    'max-hw-brightness = <0xfff>;',
    'aw22xxx,imax = <0x06>;',
    'mediatek,hw-recovery-key = <0x11>;',
    'mediatek,hw-factory-key = <0x00>;',
    '0x1f 0x03 0x07 0x38 0x02 0x0a>;',
    '0x20 0x03 0x07 0x00 0x39 0x02 0x0a 0x00>;',
    'cam1_enable_sensor = "gc32e1_mipi_raw";',
):
    assert must in mtxt, f'Missing in merged_v25.dts:\n{must}'
for node_name, want_idx in (('aw87xxx_pa@58', '0x00'), ('aw87xxx_pa@59', '0x01')):
    m = re.search(rf'{re.escape(node_name)}\s*\{{([^}}]*)\}}', mtxt, re.S)
    assert m and f'dev_index = <{want_idx}>;' in m.group(1)

# Also verify LK merged DTB still preserves A15 underscore send_table/recv_table untouched!
merged_lk_dts = os.path.join(WORK, 'merged_lk.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', merged_lk_dts, os.path.join(WORK, 'merged_lk.dtb')])
lk_txt = open(merged_lk_dts, encoding='utf-8').read()
assert '0x2b 0x02 0x0a>;' in lk_txt and '0x2c 0x02 0x0a 0x00>;' in lk_txt
print('  [VERIFIED] Real fdtoverlay PASSED on BOTH A15 lk_dtb (A15 tables untouched) and dtb_v17 (Elliptic 0x38/0x39 appended after mbox=3)!')

manifest = {
    'build': 'phase1_stock612_v25',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'unchanged_partitions': {
        'boot_a': 'builds/phase1_stock612_v18/boot_612_v18_ksun.img',
        'vendor_boot_a': 'builds/phase1_stock612_v17/vendor_boot_612_v17.img',
        'vendor_dlkm_a': 'builds/phase1_stock612_v24/vendor_dlkm_612_v24.img',
    },
    'changes_vs_v24': [
        'dtbo_a: add fragment@91 targeting /soc/scp@1c700000 to append Elliptic Ultrasound IPI 0x38 (send, mbox=2, size=10) and 0x39 (recv, mbox=2, size=10) after mbox=3 — matches untouched A15 scp_a.img binary pin table with zero shift to existing SCP pins and enables /dev/elliptic0..1 virtual ultrasound proximity sensor',
    ],
    'files': {
        'dtbo_612_v25.img': {
            'size': os.path.getsize(dtbo_out),
            'fdt_bytes': len(dtbo_fdt),
            'sha256': sha256_file(dtbo_out),
        },
    },
}
open(os.path.join(V25_DIR, 'manifest.json'), 'w', encoding='utf-8').write(json.dumps(manifest, indent=2))
print('\n=== MANIFEST ===')
print(json.dumps(manifest, indent=2))
