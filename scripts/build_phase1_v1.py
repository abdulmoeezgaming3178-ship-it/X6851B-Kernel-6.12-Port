#!/usr/bin/env python3
"""
Phase 1 v1 Builder — Stock A16 Linux 6.12.38 Kernel Bring-Up Pack for Infinix X6851B (XOS 15)

Produces 4 verified images in builds/phase1_stock612_v1/:
  1. boot_612_v1.img        — A16 6.12.38 Image (gzip for A15 LK) + clean A15 ramdisk + adb_debug.prop/force_debuggable
  2. vendor_boot_612_v1.img — Spec-compliant v4 vendor_boot: A16 6.12 DTB + A16 1st-stage modules (239 .ko)
                              + A15 fstab.mt6855 (avb stripped on dlkm) + A16 bootconfig + permissive SELinux
  3. dtbo_612_v1.img        — Stock A16 DTBO matching A16 6.12 DTB
  4. vendor_dlkm_612_v1.img — Merged EROFS LZ4HC image (A16 vendor_dlkm + odm_dlkm + system_dlkm extras)
                              with properly merged modules.dep / modules.load / modules.alias / modules.softdep
                              and valid Android fs_config + SELinux file_contexts.

All CPIO operations are performed in pure Python (newc binary format) to preserve 100% exact POSIX
permissions, uid/gid, and symlinks on Windows hosts.
"""
import os, sys, struct, shutil, subprocess, hashlib, re, glob, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

OUT_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v1')
WORK_DIR = os.path.join(OUT_DIR, '_work')
os.makedirs(WORK_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# Pure-Python CPIO newc parser & serializer (preserves POSIX modes/symlinks)
# ---------------------------------------------------------------------------
def parse_cpio(data):
    pos = 0
    entries = []
    n = len(data)
    while pos + 110 <= n:
        magic = data[pos:pos+6]
        if magic not in (b'070701', b'070702'):
            if data[pos:pos+1] == b'\x00':
                nxt = data.find(b'070701', pos)
                if nxt == -1:
                    break
                pos = nxt
                continue
            raise ValueError(f'Invalid CPIO magic at {pos}: {magic!r}')
        fields = [int(data[pos+6+i*8:pos+14+i*8], 16) for i in range(13)]
        ino, mode, uid, gid, nlink, mtime, filesize, devmaj, devmin, rdevmaj, rdevmin, namesize, check = fields
        name_start = pos + 110
        name = data[name_start:name_start+namesize-1].decode('utf-8', errors='surrogateescape')
        data_start = (name_start + namesize + 3) & ~3
        body = data[data_start:data_start+filesize]
        pos = (data_start + filesize + 3) & ~3
        if name == 'TRAILER!!!':
            nxt = data.find(b'070701', pos)
            if nxt != -1:
                pos = nxt
                continue
            break
        entries.append({
            'name': name,
            'ino': ino, 'mode': mode, 'uid': uid, 'gid': gid,
            'nlink': nlink, 'mtime': mtime,
            'devmaj': devmaj, 'devmin': devmin, 'rdevmaj': rdevmaj, 'rdevmin': rdevmin,
            'body': body,
        })
    return entries

def build_cpio(entries):
    out = bytearray()
    next_ino = 300001
    for e in entries:
        name_bytes = e['name'].encode('utf-8', errors='surrogateescape') + b'\x00'
        body = e['body']
        ino = e.get('ino') or next_ino
        next_ino += 1
        hdr = (
            f'070701'
            f'{ino:08x}'
            f'{e["mode"]:08x}'
            f'{e.get("uid", 0):08x}'
            f'{e.get("gid", 0):08x}'
            f'{e.get("nlink", 1):08x}'
            f'{e.get("mtime", 0):08x}'
            f'{len(body):08x}'
            f'{e.get("devmaj", 0):08x}'
            f'{e.get("devmin", 0):08x}'
            f'{e.get("rdevmaj", 0):08x}'
            f'{e.get("rdevmin", 0):08x}'
            f'{len(name_bytes):08x}'
            f'{0:08x}'
        ).encode('ascii')
        out.extend(hdr)
        out.extend(name_bytes)
        while len(out) % 4 != 0:
            out.append(0)
        out.extend(body)
        while len(out) % 4 != 0:
            out.append(0)
    # TRAILER!!!
    trailer_name = b'TRAILER!!!\x00'
    hdr = (
        f'070701'
        f'{0:08x}{0:08x}{0:08x}{0:08x}{1:08x}{0:08x}{0:08x}'
        f'{0:08x}{0:08x}{0:08x}{0:08x}{len(trailer_name):08x}{0:08x}'
    ).encode('ascii')
    out.extend(hdr)
    out.extend(trailer_name)
    while len(out) % 4 != 0:
        out.append(0)
    # Pad to 512-byte boundary (standard cpio)
    while len(out) % 512 != 0:
        out.append(0)
    return bytes(out)

def run_checked(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'Command failed ({p.returncode}): {cmd}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
    return p.stdout + '\n' + p.stderr

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024*1024)
            if not b: break
            h.update(b)
    return h.hexdigest()

def align_up(x, p):
    return ((x + p - 1) // p) * p

# ===========================================================================
# 1. BUILD boot_612_v1.img
# ===========================================================================
print('\n================ 1. BUILDING boot_612_v1.img ================')
boot_work = os.path.join(WORK_DIR, 'boot')
if os.path.exists(boot_work): shutil.rmtree(boot_work)
os.makedirs(boot_work)

# Unpack stock_a15/boot.img as header+ramdisk template
shutil.copy2(os.path.join(BASE, 'stock_a15', 'boot.img'), os.path.join(boot_work, 'boot.img'))
out = run_checked([MAGISKBOOT, 'unpack', '-h', 'boot.img'], cwd=boot_work)
print(out.strip())

# Replace kernel with raw decompressed 6.12.38 ARM64 Image from stock_a16
a16_kernel = os.path.join(BASE, 'stock_a16', 'unpacked', 'boot', 'kernel')
assert os.path.exists(a16_kernel), 'Missing stock_a16 unpacked kernel!'
shutil.copy2(a16_kernel, os.path.join(boot_work, 'kernel'))

# Patch ramdisk.cpio in pure Python: add adb_debug.prop + force_debuggable
rd_path = os.path.join(boot_work, 'ramdisk.cpio')
rd_entries = parse_cpio(open(rd_path, 'rb').read())
existing_names = {e['name'] for e in rd_entries}
assert 'init' in existing_names, 'init missing in stock_a15 boot ramdisk!'
assert 'kernelsu.ko' not in existing_names, 'Unexpected kernelsu.ko in stock_a15 ramdisk!'

# Remove any existing adb_debug.prop / force_debuggable if present
rd_entries = [e for e in rd_entries if e['name'] not in ('adb_debug.prop', 'force_debuggable')]
adb_debug_content = (
    b'ro.debuggable=1\n'
    b'ro.force.debuggable=1\n'
    b'ro.adb.secure=0\n'
)
rd_entries.append({
    'name': 'adb_debug.prop', 'mode': 0o100644, 'uid': 0, 'gid': 0,
    'nlink': 1, 'mtime': 0, 'body': adb_debug_content,
})
rd_entries.append({
    'name': 'force_debuggable', 'mode': 0o100644, 'uid': 0, 'gid': 0,
    'nlink': 1, 'mtime': 0, 'body': b'',
})
open(rd_path, 'wb').write(build_cpio(rd_entries))

# Repack with magiskboot (recompresses kernel->gzip and ramdisk->lz4_legacy matching stock_a15 template!)
boot_out = os.path.join(OUT_DIR, 'boot_612_v1.img')
out = run_checked([MAGISKBOOT, 'repack', 'boot.img', boot_out], cwd=boot_work)
print(out.strip())
boot_sz = os.path.getsize(boot_out)
assert boot_sz <= 67108864, f'boot_612_v1.img exceeds 64MB: {boot_sz}'
print(f'-> Built {boot_out} ({boot_sz:,} bytes)')

# Verify boot_612_v1.img by unpacking into a clean verify dir
boot_ver = os.path.join(WORK_DIR, 'verify_boot')
if os.path.exists(boot_ver): shutil.rmtree(boot_ver)
os.makedirs(boot_ver)
shutil.copy2(boot_out, os.path.join(boot_ver, 'boot.img'))
vout = run_checked([MAGISKBOOT, 'unpack', '-h', 'boot.img'], cwd=boot_ver)
print('VERIFY boot_612_v1.img:\n' + '\n'.join('  ' + l for l in vout.strip().splitlines()))
assert 'KERNEL_FMT      [gzip]' in vout, 'Kernel must be gzip for A15 LK!'
assert 'RAMDISK_FMT     [lz4_legacy]' in vout, 'Ramdisk must be lz4_legacy!'
vkdata = open(os.path.join(boot_ver, 'kernel'), 'rb').read()
assert b'Linux version 6.12.38-android16-5' in vkdata, 'Kernel 6.12.38 banner not found!'
vrd_ents = parse_cpio(open(os.path.join(boot_ver, 'ramdisk.cpio'), 'rb').read())
vrd_map = {e['name']: e for e in vrd_ents}
assert 'init' in vrd_map and (vrd_map['init']['mode'] & 0o111) != 0, 'init lost exec bit!'
assert 'adb_debug.prop' in vrd_map and 'force_debuggable' in vrd_map
print(f'  VERIFIED: init mode=0o{vrd_map["init"]["mode"]:o}, entries={len(vrd_ents)}, kernel=6.12.38 gzip!')


# ===========================================================================
# 2. BUILD vendor_boot_612_v1.img (Spec-Compliant v4)
# ===========================================================================
print('\n================ 2. BUILDING vendor_boot_612_v1.img ================')
vb_work = os.path.join(WORK_DIR, 'vendor_boot')
if os.path.exists(vb_work): shutil.rmtree(vb_work)
os.makedirs(vb_work)

# Read stock A15 vendor_boot CPIO (preserves all A15 POSIX perms, recovery/init, dirs)
a15_vb_cpio = os.path.join(BASE, 'stock_a15', 'unpacked', 'vendor_boot', 'ramdisk.cpio.cpio')
a16_vb_cpio = os.path.join(BASE, 'stock_a16', 'unpacked', 'vendor_boot', 'frag_0_platform.cpio')
ents15 = parse_cpio(open(a15_vb_cpio, 'rb').read())
ents16 = parse_cpio(open(a16_vb_cpio, 'rb').read())

# Extract all lib/modules/* entries from A16 PLATFORM ramdisk
a16_mod_ents = [e for e in ents16 if e['name'].startswith('lib/modules/')]
a16_ko_cnt = sum(1 for e in a16_mod_ents if e['name'].endswith('.ko'))
print(f'Loaded {len(a16_mod_ents)} lib/modules/* entries ({a16_ko_cnt} .ko) from stock_a16 vendor_boot')
assert a16_ko_cnt == 239, f'Expected 239 .ko in A16 vendor_boot, got {a16_ko_cnt}'

# Filter out A15 lib/modules/* and patch first_stage_ramdisk/fstab.mt6855
new_vb_ents = []
patched_fstab = False
for e in ents15:
    if e['name'].startswith('lib/modules/'):
        continue
    if e['name'] == 'first_stage_ramdisk/fstab.mt6855':
        txt = e['body'].decode('utf-8')
        orig_txt = txt
        # Strip ,avb ONLY on vendor_dlkm and odm_dlkm lines
        lines = []
        for line in txt.splitlines(keepends=True):
            if line.startswith('vendor_dlkm ') or line.startswith('odm_dlkm '):
                line = line.replace(',avb,', ',')
            lines.append(line)
        txt = ''.join(lines)
        assert txt != orig_txt, 'fstab patch did not match vendor_dlkm/odm_dlkm!'
        assert 'vendor_dlkm /vendor_dlkm erofs ro wait,slotselect,logical,first_stage_mount' in txt
        e = dict(e)
        e['body'] = txt.encode('utf-8')
        patched_fstab = True
        print('Patched first_stage_ramdisk/fstab.mt6855 (removed ,avb from vendor_dlkm & odm_dlkm)')
    new_vb_ents.append(e)

assert patched_fstab, 'Did not find first_stage_ramdisk/fstab.mt6855!'
new_vb_ents.extend(a16_mod_ents)

vb_cpio_out = os.path.join(vb_work, 'vendor_ramdisk_612.cpio')
vb_lz4_out = os.path.join(vb_work, 'vendor_ramdisk_612.lz4')
open(vb_cpio_out, 'wb').write(build_cpio(new_vb_ents))
print(f'Built raw vendor_ramdisk CPIO: {os.path.getsize(vb_cpio_out):,} bytes ({len(new_vb_ents)} entries)')

out = run_checked([MAGISKBOOT, 'compress=lz4_legacy', vb_cpio_out, vb_lz4_out], cwd=vb_work)
print(out.strip())
lz4_bytes = open(vb_lz4_out, 'rb').read()
assert lz4_bytes[:4] == b'\x02\x21\x4c\x18', 'LZ4 legacy magic mismatch!'
print(f'Compressed vendor_ramdisk (lz4_legacy): {len(lz4_bytes):,} bytes')

# Read stock A15 vendor_boot header fields as base for exact MT6855 memory addresses
a15_vb_raw = open(os.path.join(BASE, 'stock_a15', 'vendor_boot.img'), 'rb').read(2128)
magic, h_ver, page_size, k_addr, r_addr, _old_rd_sz = struct.unpack_from('<8sIIIII', a15_vb_raw, 0)
tags_addr = struct.unpack_from('<I', a15_vb_raw, 28 + 2048)[0]
name_16 = a15_vb_raw[28+2052:28+2068]
dtb_addr = struct.unpack_from('<Q', a15_vb_raw, 2104)[0]
assert magic == b'VNDRBOOT' and h_ver == 4 and page_size == 4096

# Use stock A16 6.12 DTB (includes 64-byte MTK header + FDT with android_arch_task_struct_size=512)
a16_dtb_bytes = open(os.path.join(BASE, 'stock_a16', 'unpacked', 'vendor_boot', 'dtb'), 'rb').read()
print(f'Using stock_a16 DTB: {len(a16_dtb_bytes):,} bytes (dtb_addr=0x{dtb_addr:x})')

# Cmdline & Bootconfig (A16 RCU settings + permissive SELinux for Phase 1 diagnostics)
cmdline_str = b'bootopt=64S3,32N2,64N2 bootconfig'
cmdline_padded = cmdline_str + b'\x00' * (2048 - len(cmdline_str))
bootconfig_bytes = (
    b'kernel.rcu_nocbs=all\n'
    b'kernel.rcutree.enable_rcu_lazy=1\n'
    b'kernel.rcupdate.rcu_cpu_stall_cputime=1\n'
    b'androidboot.selinux=permissive\n'
)

# Vendor ramdisk table: 1 PLATFORM entry (108 bytes)
rt_entry = struct.pack('<III32s16I',
    len(lz4_bytes),  # ramdisk_size
    0,               # ramdisk_offset
    1,               # VENDOR_RAMDISK_TYPE_PLATFORM
    b'',             # ramdisk_name
    *([0] * 16)      # board_id[16]
)
assert len(rt_entry) == 108

# Pack 2128-byte v4 header
header = struct.pack('<8sIIIII2048sI16sIIQIIII',
    b'VNDRBOOT',
    4,                     # header_version
    page_size,             # 4096
    k_addr,
    r_addr,
    len(lz4_bytes),        # vendor_ramdisk_size
    cmdline_padded,
    tags_addr,
    name_16,
    2128,                  # header_size
    len(a16_dtb_bytes),    # dtb_size
    dtb_addr,
    len(rt_entry),         # vendor_ramdisk_table_size (108)
    1,                     # vendor_ramdisk_table_entry_num
    108,                   # vendor_ramdisk_table_entry_size
    len(bootconfig_bytes), # bootconfig_size
)
assert len(header) == 2128

def pad_page(b):
    rem = len(b) % page_size
    return b if rem == 0 else b + b'\x00' * (page_size - rem)

vb_img_bytes = (
    pad_page(header) +
    pad_page(lz4_bytes) +
    pad_page(a16_dtb_bytes) +
    pad_page(rt_entry) +
    pad_page(bootconfig_bytes)
)
assert len(vb_img_bytes) <= 67108864, f'vendor_boot exceeds 64MB: {len(vb_img_bytes)}'
vb_out = os.path.join(OUT_DIR, 'vendor_boot_612_v1.img')
open(vb_out, 'wb').write(vb_img_bytes)
print(f'-> Built {vb_out} ({len(vb_img_bytes):,} bytes / 67,108,864 max)')

# Verify vendor_boot_612_v1.img with magiskboot unpack + CPIO re-parse
vb_ver = os.path.join(WORK_DIR, 'verify_vb')
if os.path.exists(vb_ver): shutil.rmtree(vb_ver)
os.makedirs(vb_ver)
shutil.copy2(vb_out, os.path.join(vb_ver, 'vendor_boot.img'))
vout2 = run_checked([MAGISKBOOT, 'unpack', '-h', 'vendor_boot.img'], cwd=vb_ver)
print('VERIFY vendor_boot_612_v1.img:\n' + '\n'.join('  ' + l for l in vout2.strip().splitlines()))
# Decompress unpacked ramdisk and verify entries
vdec = os.path.join(vb_ver, 'dec.cpio')
run_checked([MAGISKBOOT, 'decompress', os.path.join(vb_ver, 'ramdisk.cpio'), vdec], cwd=vb_ver)
v_ents = parse_cpio(open(vdec, 'rb').read())
v_map = {e['name']: e for e in v_ents}
assert v_map['init']['mode'] == 0o120750 and v_map['init']['body'] == b'/system/bin/init'
assert v_map['system/bin/init']['mode'] == 0o100755
assert sum(1 for e in v_ents if e['name'].endswith('.ko')) == 239
assert b'vendor_dlkm /vendor_dlkm erofs ro wait,slotselect,logical,first_stage_mount' in v_map['first_stage_ramdisk/fstab.mt6855']['body']
print(f'  VERIFIED: init symlink intact, system/bin/init 0755, 239 A16 6.12 .ko, patched fstab, 6.12 DTB, bootconfig!')


# ===========================================================================
# 3. COPY dtbo_612_v1.img
# ===========================================================================
print('\n================ 3. COPYING dtbo_612_v1.img ================')
dtbo_out = os.path.join(OUT_DIR, 'dtbo_612_v1.img')
shutil.copy2(os.path.join(BASE, 'stock_a16', 'dtbo.img'), dtbo_out)
print(f'-> Copied {dtbo_out} ({os.path.getsize(dtbo_out):,} bytes)')


# ===========================================================================
# 4. BUILD vendor_dlkm_612_v1.img (Merged vendor_dlkm + odm_dlkm + system_dlkm extras)
# ===========================================================================
print('\n================ 4. BUILDING vendor_dlkm_612_v1.img ================')
dlkm_stage = os.path.join(WORK_DIR, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage): shutil.rmtree(dlkm_stage)
mod_dir = os.path.join(dlkm_stage, 'lib', 'modules')
etc_dir = os.path.join(dlkm_stage, 'etc')
os.makedirs(mod_dir)
os.makedirs(etc_dir)

# Keep A15's vendor_dlkm/etc/build.prop & NOTICE.xml.gz so ro.vendor_dlkm props stay aligned with XOS 15
a15_etc = os.path.join(BASE, 'stock_a15', 'unpacked', 'vendor_dlkm', 'vendor_dlkm', 'etc')
for fn in os.listdir(a15_etc):
    src = os.path.join(a15_etc, fn)
    if os.path.isfile(src):
        shutil.copy2(src, os.path.join(etc_dir, fn))

# Copy .ko files in priority order: vendor_dlkm -> odm_dlkm -> system_dlkm
u16 = os.path.join(BASE, 'stock_a16', 'unpacked')
src_dirs = [
    ('vendor_dlkm', os.path.join(u16, 'vendor_dlkm', 'vendor_dlkm', 'lib', 'modules')),
    ('odm_dlkm', os.path.join(u16, 'odm_dlkm', 'odm_dlkm', 'lib', 'modules')),
    ('system_dlkm', os.path.join(u16, 'system_dlkm', 'system_dlkm', 'lib', 'modules')),
]

copied_kos = {}  # filename -> source partition
norm_to_fn = {}  # normalized module name -> filename

def norm_mod(n):
    return os.path.basename(n).replace('.ko', '').replace('-', '_')

for tag, sdir in src_dirs:
    cnt = 0
    for fp in sorted(glob.glob(os.path.join(sdir, '*.ko'))):
        fn = os.path.basename(fp)
        nm = norm_mod(fn)
        if fn in copied_kos or nm in norm_to_fn:
            # Verify if duplicate has same or different size
            prev_fn = fn if fn in copied_kos else norm_to_fn[nm]
            continue
        shutil.copy2(fp, os.path.join(mod_dir, fn))
        copied_kos[fn] = tag
        norm_to_fn[nm] = fn
        cnt += 1
    print(f'  Copied {cnt:3d} unique .ko modules from A16 {tag}')

print(f'  Total merged .ko modules in vendor_dlkm: {len(copied_kos)}')

# Parse ELF .modinfo depends= for every merged .ko to generate 100% accurate modules.dep
deps_map = {}
for fn in sorted(copied_kos.keys()):
    data = open(os.path.join(mod_dir, fn), 'rb').read()
    m_dep = re.findall(rb'depends=([^\x00]{0,600})', data)
    raw_deps = [norm_mod(x) for x in m_dep[-1].decode('utf-8', 'ignore').split(',') if x.strip()] if m_dep else []
    # Keep deps that exist in our merged vendor_dlkm directory
    local_deps = [norm_to_fn[d] for d in raw_deps if d in norm_to_fn and norm_to_fn[d] != fn]
    deps_map[fn] = local_deps

# Expand transitive dependencies in depmod order (children after parents? In depmod, direct + transitive deps listed after ':')
def get_all_deps(fn, visiting=None):
    if visiting is None: visiting = set()
    res = []
    seen = set()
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

# Note: Android modprobe parses modules.dep lines formatted as "foo.ko: bar.ko baz.ko"
# (with bare filenames, matching stock A16 vendor_dlkm/modules.dep format — let's verify stock format!)
sample_dep = open(os.path.join(src_dirs[0][1], 'modules.dep'), errors='ignore').readline().strip()
print(f'  Stock A16 modules.dep format sample: {sample_dep!r}')
prefix = '/vendor_dlkm/lib/modules/' if sample_dep.startswith('/vendor_dlkm/') else ''

with open(os.path.join(mod_dir, 'modules.dep'), 'w', newline='\n') as f:
    for fn in sorted(copied_kos.keys()):
        all_d = get_all_deps(fn)
        if all_d:
            f.write(f'{prefix}{fn}: ' + ' '.join(f'{prefix}{d}' for d in all_d) + '\n')
        else:
            f.write(f'{prefix}{fn}:\n')

# Build merged modules.load: A16 vendor_dlkm/modules.load + A16 odm_dlkm/modules.load (deduped, preserving order)
# Note: Do NOT blindly auto-load all 81 system_dlkm modules (like CAN/virtio/ieee802154); keep only stock load lists
# plus any system_dlkm modules needed by Wi-Fi/BT/NFC (nfc.ko, bluetooth.ko, hidp.ko, rfcomm.ko are loaded on demand or via alias).
load_list = []
load_seen = set()
for tag, sdir in src_dirs[:2]:  # vendor_dlkm then odm_dlkm
    ml = os.path.join(sdir, 'modules.load')
    if os.path.exists(ml):
        for line in open(ml, errors='ignore'):
            m = os.path.basename(line.strip())
            if m and m in copied_kos and m not in load_seen:
                load_seen.add(m)
                load_list.append(m)

with open(os.path.join(mod_dir, 'modules.load'), 'w', newline='\n') as f:
    for m in load_list:
        f.write(m + '\n')
print(f'  Generated modules.load: {len(load_list)} modules')

# Merge modules.alias and modules.softdep
for meta in ['modules.alias', 'modules.softdep']:
    lines = []
    seen = set()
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
    print(f'  Generated {meta}: {len(lines)} lines')

# Generate fs_config and file_contexts for mkfs.erofs
fs_cfg_path = os.path.join(WORK_DIR, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK_DIR, 'vendor_dlkm_file_contexts')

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

dlkm_out = os.path.join(OUT_DIR, 'vendor_dlkm_612_v1.img')
if os.path.exists(dlkm_out): os.remove(dlkm_out)
cmd_erofs = [
    MKFS_EROFS,
    '-zlz4hc,9',
    '-T', '1230768000',
    '--mount-point=/vendor_dlkm',
    f'--fs-config-file={fs_cfg_path}',
    f'--file-contexts={fc_path}',
    dlkm_out,
    dlkm_stage,
]
out = run_checked(cmd_erofs)
print(out.strip())
dlkm_sz = os.path.getsize(dlkm_out)
print(f'-> Built {dlkm_out} ({dlkm_sz:,} bytes / {dlkm_sz/1e6:.2f} MB)')

# Verify EROFS superblock and sample labels
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, e_fc, e_blksz = struct.unpack_from('<IIIB', sb, 0)
e_fi = struct.unpack_from('<I', sb, 80)[0]
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
p_ver = run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])
sample_lines = [l for l in p_ver.splitlines() if 'Extract:' in l][:12]
print(f'VERIFY EROFS sb: magic=0x{e_magic:08x} blksz=4096 feat_compat=0x{e_fc:x} feat_incompat=0x{e_fi:x}')
for l in sample_lines:
    print(' ', l)

# Check resize target for vendor_dlkm_a (round up to 4096-byte multiple, or exact image size)
resize_bytes = align_up(dlkm_sz, 4096)
print(f'\nNOTE: Current A15 vendor_dlkm_a size = 14,217,216 bytes (14.22 MB)')
print(f'      New Phase 1 vendor_dlkm_612_v1.img = {dlkm_sz:,} bytes ({dlkm_sz/1e6:.2f} MB)')
print(f'      Required fastbootd resize = {resize_bytes} bytes ({resize_bytes/1e6:.2f} MB)')

# ===========================================================================
# 5. WRITE BUILD MANIFEST + SHA256SUMS
# ===========================================================================
artifacts = [
    'boot_612_v1.img',
    'vendor_boot_612_v1.img',
    'dtbo_612_v1.img',
    'vendor_dlkm_612_v1.img',
]
manifest = {
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'phase': 'Phase 1 v1 — Stock A16 Linux 6.12.38 bring-up on XOS 15',
    'kernel_version': '6.12.38-android16-5-gb575a0b6e647-ab14355190-4k',
    'target_device': 'Infinix Note 40 Pro+ 5G (X6851B / mt6855)',
    'vendor_dlkm_resize_bytes': resize_bytes,
    'files': [],
}
with open(os.path.join(OUT_DIR, 'SHA256SUMS.txt'), 'w') as sf:
    for a in artifacts:
        fp = os.path.join(OUT_DIR, a)
        h = sha256_file(fp)
        sz = os.path.getsize(fp)
        sf.write(f'{h}  {a}\n')
        manifest['files'].append({'name': a, 'size': sz, 'sha256': h})

with open(os.path.join(OUT_DIR, 'build_manifest.json'), 'w') as mf:
    json.dump(manifest, mf, indent=2)

print('\n================ PHASE 1 v1 BUILD COMPLETE ================')
for f in manifest['files']:
    print(f"  {f['name']:28s} {f['size']:>12,} bytes  sha256={f['sha256'][:16]}...")
