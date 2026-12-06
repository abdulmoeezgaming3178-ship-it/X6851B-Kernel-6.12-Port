#!/usr/bin/env python3
"""
Phase 1 v4 Builder — Fixes Linux 6.12.38 Kernel Panic at +0.358s in `log_store.ko` (`init_module+0x1c/0x48`)

Root cause from v3 pstore_console-ramoops-0 & PROC_CUR_TSK.bin:
  Linux 6.12.38-android16-5 booted all 8 ARM64 cores, initialized pstore/ramoops, launched /init
  first-stage, and loaded modules #1-#11 (pkvm_mgmt, pkvm_hypmmu, mrdump, mkp, bootprof,
  dbgtop_drm, mtk_sync, mtk_disp_notify, aee_aed, aee_hangdet, monitor_hang, mtk_printk_ctrl).
  Then module #12 (`log_store.ko`) panicked with:
    [0.358340][T1] log_store: sram header sig 0xabcd1234.
    [0.358347][T1] log_store: sram header DRAM buff is null.
    [0.358357][T1] Unable to handle kernel NULL pointer dereference at virtual address 0000000000000090
    pc : init_module+0x1c/0x48 [log_store]

  Exact mechanism (verified by ELF64 disassembly of A16 log_store.ko):
    1. A15 lk_a writes SRAM header signature 0xabcd1234 at 0x11df00; A16 log_store_sram_init()
       checks for 0x25011387, rejects the header, prints "sram header DRAM buff is null", and sets
       sram_header = NULL and sram_dram_buff = NULL.
    2. log_store_late_init() and all other exported functions (including tran_record_devmsg_api used
       by cache-parity, device-apc-common, and emi-mpu) properly NULL-check sram_header /
       sram_dram_buff / g_tran_devmsg_buffer.
    3. However, Transsion's custom tail in log_store_init() (.init.text+0x18..0x2c) loads
       x8 = sram_header and immediately executes `ldr w0, [x8, #0x90]` (0xb9409100) WITHOUT
       checking `if (!sram_header)` -> instant NULL pointer dereference at 0x0000000000000090!

Fix:
  1. Patch the single 4-byte instruction at log_store.ko .init.text+0x20 (file offset 0x2d94):
       0xb9409100 (`ldr w0, [x8, #0x90]`) -> 0x14000004 (`b .init.text+0x30` -> return 0).
     (A16 GKI 6.12 has CONFIG_MODULE_SIG_FORCE not set, and log_store.ko is unsigned out-of-tree.)
  2. Fix the stock Transsion spacing typo in vendor_boot lib/modules/modules.softdep:
       `softdep mt6855_dcm pre:mtk_dcm.ko` -> `softdep mt6855_dcm pre: mtk_dcm`
  3. Repack vendor_boot_612_v4.img in pure Python CPIO (preserving all POSIX perms/symlinks)
     using the proven v3 DTB (0 missing DTBO fixups + all A15 LK compat properties).
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V1_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v1')
V3_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v3')
V4_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v4')
WORK = os.path.join(V4_DIR, '_work')
os.makedirs(WORK, exist_ok=True)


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


# Pure-Python CPIO newc parser & serializer (preserves 100% POSIX modes/symlinks/devnodes)
def parse_cpio(data):
    entries = []
    pos = 0
    n = len(data)
    while pos + 110 <= n:
        magic = data[pos:pos + 6]
        if magic not in (b'070701', b'070702'):
            raise ValueError(f'Invalid CPIO magic at {pos}: {magic!r}')
        fields = [int(data[pos + 6 + i * 8:pos + 14 + i * 8], 16) for i in range(13)]
        (ino, mode, uid, gid, nlink, mtime, filesize, devmajor, devminor,
         rdevmajor, rdevminor, namesize, check) = fields
        name_start = pos + 110
        name_bytes = data[name_start:name_start + namesize]
        name = name_bytes.rstrip(b'\x00').decode('utf-8', errors='surrogateescape')
        data_start = (name_start + namesize + 3) & ~3
        body = data[data_start:data_start + filesize]
        pos = (data_start + filesize + 3) & ~3
        if name == 'TRAILER!!!':
            break
        entries.append({
            'ino': ino, 'mode': mode, 'uid': uid, 'gid': gid, 'nlink': nlink,
            'mtime': mtime, 'devmajor': devmajor, 'devminor': devminor,
            'rdevmajor': rdevmajor, 'rdevminor': rdevminor, 'check': check,
            'name': name, 'body': body
        })
    return entries


def build_cpio(entries):
    out = bytearray()
    for e in entries:
        nb = e['name'].encode('utf-8', errors='surrogateescape') + b'\x00'
        body = e['body']
        hdr = (
            f'070701'
            f'{e["ino"]:08x}{e["mode"]:08x}{e["uid"]:08x}{e["gid"]:08x}'
            f'{e["nlink"]:08x}{e["mtime"]:08x}{len(body):08x}'
            f'{e["devmajor"]:08x}{e["devminor"]:08x}'
            f'{e["rdevmajor"]:08x}{e["rdevminor"]:08x}'
            f'{len(nb):08x}{e["check"]:08x}'
        ).encode('ascii')
        out.extend(hdr)
        out.extend(nb)
        while len(out) % 4:
            out.append(0)
        out.extend(body)
        while len(out) % 4:
            out.append(0)
    # TRAILER!!!
    tb = b'TRAILER!!!\x00'
    thdr = f'070701{0:08x}{0:08x}{0:08x}{0:08x}{1:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(tb):08x}{0:08x}'.encode('ascii')
    out.extend(thdr)
    out.extend(tb)
    while len(out) % 512:
        out.append(0)
    return bytes(out)


def patch_log_store_ko(ko_bytes):
    buf = bytearray(ko_bytes)
    assert buf[:4] == b'\x7fELF' and buf[4] == 2, 'Not ELF64!'
    e_shoff = struct.unpack_from('<Q', buf, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', buf, 58)
    shs = [struct.unpack_from('<IIQQQQIIQQ', buf, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    shstr = bytes(buf[shs[e_shstrndx][4]:shs[e_shstrndx][4] + shs[e_shstrndx][5]])

    def gs(idx):
        return shstr[idx:shstr.find(b'\x00', idx)].decode('utf-8', errors='replace')

    init_sec = [s for s in shs if gs(s[0]) == '.init.text']
    assert len(init_sec) == 1, 'Expected exactly one .init.text section'
    init_off = init_sec[0][4]
    patch_off = init_off + 0x20

    # Verify exact surrounding instructions of init_module:
    #   +0x18: 90000008  adrp x8, sram_header
    #   +0x1c: f9400108  ldr  x8, [x8, #:lo12:sram_header]
    #   +0x20: b9409100  ldr  w0, [x8, #0x90]   <-- NULL DEREF! Patch -> 14000004 (b +0x30)
    #   +0x30: 2a1f03e0  mov  w0, wzr
    w_18, w_1c, w_20 = struct.unpack_from('<III', buf, init_off + 0x18)
    w_30 = struct.unpack_from('<I', buf, init_off + 0x30)[0]
    assert (w_18, w_1c, w_20, w_30) == (0x90000008, 0xf9400108, 0xb9409100, 0x2a1f03e0), \
        f'Unexpected log_store init_module insns: {w_18:08x} {w_1c:08x} {w_20:08x} {w_30:08x}'

    struct.pack_into('<I', buf, patch_off, 0x14000004)  # b .init.text+0x30 (return 0)
    print(f'  [OK] Patched log_store.ko @ file+0x{patch_off:x} (.init.text+0x20): 0xb9409100 -> 0x14000004 (b +0x30)')
    return bytes(buf)


def wrap_dt_table(fdt_bytes):
    hdr = struct.pack('>8I', 0xd7b7ab1e, 64 + len(fdt_bytes), 32, 32, 1, 32, 2048, 0)
    ent = struct.pack('>8I', len(fdt_bytes), 64, 0, 0, 0, 0, 0, 0)
    return hdr + ent + fdt_bytes


print('=== 1. PATCHING vendor_ramdisk_612.cpio (log_store.ko + modules.softdep) ===')
v1_cpio_path = os.path.join(V1_DIR, '_work', 'vendor_boot', 'vendor_ramdisk_612.cpio')
entries = parse_cpio(open(v1_cpio_path, 'rb').read())
print(f'  Loaded {len(entries)} entries from v1 vendor_ramdisk_612.cpio')

patched_ls = False
patched_sd = False
for e in entries:
    if e['name'] == 'lib/modules/log_store.ko':
        e['body'] = patch_log_store_ko(e['body'])
        patched_ls = True
    elif e['name'] == 'lib/modules/modules.softdep':
        txt = e['body'].decode('utf-8')
        new_txt = txt.replace('softdep mt6855_dcm pre:mtk_dcm.ko', 'softdep mt6855_dcm pre: mtk_dcm')
        assert new_txt != txt, 'modules.softdep typo not found!'
        e['body'] = new_txt.encode('utf-8')
        patched_sd = True
        print('  [OK] Fixed lib/modules/modules.softdep spacing typo (pre:mtk_dcm.ko -> pre: mtk_dcm)')

assert patched_ls and patched_sd

vb_cpio_out = os.path.join(WORK, 'vendor_ramdisk_612_v4.cpio')
vb_lz4_out = os.path.join(WORK, 'vendor_ramdisk_612_v4.lz4')
open(vb_cpio_out, 'wb').write(build_cpio(entries))
run_checked([MAGISKBOOT, 'compress=lz4_legacy', vb_cpio_out, vb_lz4_out], cwd=WORK)
lz4_bytes = open(vb_lz4_out, 'rb').read()
print(f'  Compressed vendor_ramdisk_612_v4.lz4: {len(lz4_bytes):,} bytes')

print('\n=== 2. PACKING vendor_boot_612_v4.img (with v3 DTB + v4 ramdisk) ===')
dtb_v3_fdt = open(os.path.join(V3_DIR, '_work', 'dtb_v3.dtb'), 'rb').read()
assert dtb_v3_fdt[:4] == b'\xd0\x0d\xfe\xed'
dtb_v3_wrapped = wrap_dt_table(dtb_v3_fdt)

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
    len(dtb_v3_wrapped), dtb_addr, len(rt_entry), 1, 108, len(bootconfig_bytes)
)


def pad_page(b):
    rem = len(b) % page_size
    return b if rem == 0 else b + b'\x00' * (page_size - rem)


vb_v4_bytes = pad_page(header) + pad_page(lz4_bytes) + pad_page(dtb_v3_wrapped) + pad_page(rt_entry) + pad_page(bootconfig_bytes)
vb_v4_out = os.path.join(V4_DIR, 'vendor_boot_612_v4.img')
open(vb_v4_out, 'wb').write(vb_v4_bytes)

print('\n=== 3. ROUND-TRIP VERIFICATION OF vendor_boot_612_v4.img ===')
vdir = os.path.join(WORK, 'verify_vb_v4')
if os.path.exists(vdir):
    shutil.rmtree(vdir)
os.makedirs(vdir)
shutil.copy2(vb_v4_out, os.path.join(vdir, 'vendor_boot.img'))
vout = run_checked([MAGISKBOOT, 'unpack', '-h', 'vendor_boot.img'], cwd=vdir)
print('\n'.join('  ' + l for l in vout.strip().splitlines()))
vdec = os.path.join(vdir, 'dec.cpio')
run_checked([MAGISKBOOT, 'decompress', os.path.join(vdir, 'ramdisk.cpio'), vdec], cwd=vdir)
v_ents = parse_cpio(open(vdec, 'rb').read())
v_map = {e['name']: e for e in v_ents}
assert v_map['init']['mode'] & 0o170000 == 0o120000, 'init symlink broken!'
assert v_map['system/bin/init']['mode'] & 0o777 == 0o755, 'system/bin/init mode broken!'
assert b'vendor_dlkm /vendor_dlkm erofs ro wait,slotselect,logical,first_stage_mount' in v_map['first_stage_ramdisk/fstab.mt6855']['body']
ls_ver = v_map['lib/modules/log_store.ko']['body']
assert struct.unpack_from('<I', ls_ver, 0x2d94)[0] == 0x14000004, 'log_store.ko patch verification failed!'
assert b'softdep mt6855_dcm pre: mtk_dcm' in v_map['lib/modules/modules.softdep']['body']
assert open(os.path.join(vdir, 'dtb'), 'rb').read() == dtb_v3_wrapped
print('  [VERIFIED] init symlink, system/bin/init 0755, fstab, log_store.ko patch (0x14000004 @ 0x2d94), softdep, v3 DTB ALL OK!')

# Copy unchanged boot, dtbo, vendor_dlkm from v3
shutil.copy2(os.path.join(V3_DIR, 'boot_612_v3.img'), os.path.join(V4_DIR, 'boot_612_v4.img'))
shutil.copy2(os.path.join(V3_DIR, 'dtbo_612_v3.img'), os.path.join(V4_DIR, 'dtbo_612_v4.img'))
shutil.copy2(os.path.join(V3_DIR, 'vendor_dlkm_612_v3.img'), os.path.join(V4_DIR, 'vendor_dlkm_612_v4.img'))

manifest = {
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'phase': 'Phase 1 v4 — Patched log_store.ko NULL-deref in init_module (+0x20: 0xb9409100 -> 0x14000004) + modules.softdep fix',
    'kernel_version': '6.12.38-android16-5-gb575a0b6e647-ab14355190-4k',
    'vendor_dlkm_resize_bytes': os.path.getsize(os.path.join(V4_DIR, 'vendor_dlkm_612_v4.img')),
    'files': []
}
with open(os.path.join(V4_DIR, 'SHA256SUMS.txt'), 'w') as sf:
    for fn in ['boot_612_v4.img', 'vendor_boot_612_v4.img', 'dtbo_612_v4.img', 'vendor_dlkm_612_v4.img']:
        fp = os.path.join(V4_DIR, fn)
        h = sha256_file(fp)
        sz = os.path.getsize(fp)
        sf.write(f'{h}  {fn}\n')
        manifest['files'].append({'name': fn, 'size': sz, 'sha256': h})
open(os.path.join(V4_DIR, 'build_manifest.json'), 'w').write(json.dumps(manifest, indent=2))

print('\n================ PHASE 1 v4 BUILD COMPLETE ================')
for f in manifest['files']:
    print(f"  {f['name']:28s} {f['size']:>12,} bytes  sha256={f['sha256'][:16]}...")
