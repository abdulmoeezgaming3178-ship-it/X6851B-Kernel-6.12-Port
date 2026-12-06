#!/usr/bin/env python3
"""
Build dtbo_612_v18.img (brightness fix: max-brightness=0xff, max-hw-brightness=0xfff
matching A12 lights-service 0..255 -> A16 nt37703a 0..4095 -> 100% stock A15 peak 3197/4095)
and verify boot_612_v18_ksun.img + dtbo_612_v18.img (with real fdtoverlay).
"""
import os, re, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
DTC = os.path.join(TOOLS, 'dtc.exe')
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V17_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v17')
V18_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v18')
WORK = os.path.join(V18_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

DTC_FLAGS = [
    '-Wno-unit_address_vs_reg', '-Wno-simple_bus_reg', '-Wno-graph_child_address',
    '-Wno-pwms_property', '-Wno-avoid_unnecessary_addr_size', '-Wno-alias_paths',
    '-Wno-unique_unit_address', '-Wno-gpios_property', '-Wno-interrupts_property',
]

def run_checked(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"CMD FAILED: {cmd}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}")
    return p.stdout

def wrap_dt_table(fdt_bytes, pad_to_size=8388608):
    hdr = struct.pack('>8I', 0xd7b7ab1e, 32 + 32 + len(fdt_bytes), 32, 32, 1, 32, 0, 0)
    ent = struct.pack('>8I', len(fdt_bytes), 64, 0, 0, 0, 0, 0, 0)
    out = hdr + ent + fdt_bytes
    if pad_to_size:
        assert len(out) <= pad_to_size
        out += b'\x00' * (pad_to_size - len(out))
    return out

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for ch in iter(lambda: f.read(1 << 20), b''):
            h.update(ch)
    return h.hexdigest()

print("=== 1. VERIFYING boot_612_v18_ksun.img ===")
boot_ksun = os.path.join(V18_DIR, 'boot_612_v18_ksun.img')
assert os.path.exists(boot_ksun), f"Missing {boot_ksun}"
boot_sz = os.path.getsize(boot_ksun)
print(f"  boot_612_v18_ksun.img size = {boot_sz:,} B")
assert boot_sz <= 67108864, f"boot_612_v18_ksun.img exceeds 64MB ({boot_sz})"
verify_boot = os.path.join(WORK, 'verify_boot')
if os.path.exists(verify_boot):
    shutil.rmtree(verify_boot)
os.makedirs(verify_boot)
out_mb = run_checked([MAGISKBOOT, 'unpack', boot_ksun], cwd=verify_boot)
print("  magiskboot unpack OK:", [l for l in out_mb.splitlines() if l.strip()][:8])
# Verify ramdisk contains init (ksuinit), init.real, kernelsu.ko
rd_path = os.path.join(verify_boot, 'ramdisk.cpio')
assert os.path.exists(rd_path), "No ramdisk.cpio in boot_612_v18_ksun.img!"
for must in ('init', 'init.real', 'kernelsu.ko'):
    run_checked([MAGISKBOOT, 'cpio', rd_path, f'exists {must}'])
print("  [OK] Patched ramdisk contains init (ksuinit) + init.real + kernelsu.ko!")

print("\n=== 2. PATCHING dtbo_v17.dts -> dtbo_612_v18.img (100% brightness scale fix) ===")
dtbo_dts = open(os.path.join(V17_DIR, '_work', 'dtbo_v17.dts'), encoding='utf-8').read()
old_bl = (
    '\t\t\t\tmax-brightness = <0x13ff>;\n'
    '\t\t\t\tmax-hw-brightness = <0x13ff>;'
)
new_bl = (
    '\t\t\t\tmax-brightness = <0xff>;\n'
    '\t\t\t\tmax-hw-brightness = <0xfff>;'
)
assert dtbo_dts.count(old_bl) == 1, f"Expected 1 occurrence of backlight max-brightness block, got {dtbo_dts.count(old_bl)}"
dtbo_dts = dtbo_dts.replace(old_bl, new_bl, 1)

dtbo_v18_dts = os.path.join(WORK, 'dtbo_v18.dts')
dtbo_v18_raw = os.path.join(WORK, 'dtbo_v18.dtb')
open(dtbo_v18_dts, 'w', encoding='utf-8', newline='\n').write(dtbo_dts)
run_checked([DTC, '-I', 'dts', '-O', 'dtb'] + DTC_FLAGS + ['-o', dtbo_v18_raw, dtbo_v18_dts])
dtbo_fdt = open(dtbo_v18_raw, 'rb').read()
assert dtbo_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtbo_v18_img = os.path.join(V18_DIR, 'dtbo_612_v18.img')
open(dtbo_v18_img, 'wb').write(wrap_dt_table(dtbo_fdt, 8388608))
print(f"  Compiled {dtbo_v18_img}: fdt={len(dtbo_fdt):,} B, img=8,388,608 B")

print("\n=== 3. REAL fdtoverlay TEST (A15 lk_dtb + dtb_v17) ===")
wsl_v17_work = '/mnt/c/' + os.path.join(V17_DIR, '_work')[3:].replace('\\', '/')
wsl_v18_work = '/mnt/c/' + WORK[3:].replace('\\', '/')
p = subprocess.run(
    ['wsl', '-d', 'Ubuntu-24.04', '--', 'bash', '-c',
     f'set -e; fdtoverlay -i {wsl_v17_work}/lk_dtb_0_test.dtb -o {wsl_v18_work}/merged_lk.dtb {wsl_v18_work}/dtbo_v18.dtb; '
     f'fdtoverlay -i {wsl_v17_work}/dtb_v17.dtb -o {wsl_v18_work}/merged_v18.dtb {wsl_v18_work}/dtbo_v18.dtb; echo FDTOVERLAY_OK'],
    capture_output=True, text=True
)
assert p.returncode == 0 and 'FDTOVERLAY_OK' in p.stdout, f"fdtoverlay failed: {p.stdout} {p.stderr}"
merged_dts = os.path.join(WORK, 'merged_v18.dts')
run_checked([DTC, '-I', 'dtb', '-O', 'dts', '-o', merged_dts, os.path.join(WORK, 'merged_v18.dtb')])
mtxt = open(merged_dts, encoding='utf-8').read()
for must in (
    'max-brightness = <0xff>;',
    'max-hw-brightness = <0xfff>;',
    '\t\tmtk_leds {',
    '\tbattery {',
    '\tmt_charger {',
    'cam1_enable_sensor = "gc32e1_mipi_raw";',
):
    assert must in mtxt, f"Missing in merged_v18.dts: {must}"
print("  [VERIFIED] Real fdtoverlay OK on BOTH A15 lk_dtb & dtb_v17! max-brightness=0xff, max-hw-brightness=0xfff!")

manifest = {
    "build": "phase1_stock612_v18",
    "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "changes_vs_v17": [
        "boot_a: boot_612_v18_ksun.img patched with KernelSU-Next v3.4.2 (33355) aarch64_android16-6.12_kernelsu.ko + --allow-shell for instant root diagnostics (`adb shell su`)",
        "dtbo_a: dtbo_612_v18.img sets lcd-backlight max-brightness=0xff (255) and max-hw-brightness=0xfff (4095) so A12 lights-service 0..255 maps 1:1 to 100% stock A15 peak OLED brightness (3197/4095)"
    ],
    "files": {
        "boot_612_v18_ksun.img": {"size": os.path.getsize(boot_ksun), "sha256": sha256_file(boot_ksun)},
        "dtbo_612_v18.img": {"size": os.path.getsize(dtbo_v18_img), "sha256": sha256_file(dtbo_v18_img)},
    }
}
open(os.path.join(V18_DIR, 'MANIFEST.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
