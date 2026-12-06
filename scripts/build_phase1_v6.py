#!/usr/bin/env python3
"""
Phase 1 v6 Builder — Replaces A16 Kinibi 700a `mcDrvModule.ko` (API v10.0) with our Linux 6.12-compiled
Kinibi 510a `mcDrvModule.ko` (API v9.0, exact match to on-device A15 `tee_a` & XOS 15 `mcDriverDaemon`)
AND fixes `log_store.ko`'s `logstore_reset+0x38` NULL-deref during clean reboot!

Root cause from v5 expdb_29mb.bin (11,293 lines, ZERO boot panic, ZERO scp_mboxdev errors, ALL 420+ modules loaded):
  1. Stock A16 `mcDrvModule.ko` (Kinibi 700a, API v10.0) called `fc_vm_create` against on-device A15
     `tee_a` (Kinibi 510a, API v9.0) -> `ERROR -22 __smc: fc_vm_create failed (1)` -> NQ start failed ->
     Keymaster couldn't unwrap `/metadata/vold/metadata_encryption/key` -> `/data` mount failed ->
     Android Rescue Party triggered `reboot("recovery")` at t=4.223s.
  2. During `reboot("recovery")` at t=4.235s, `log_store.ko`'s `logstore_reset+0x38` dereferenced
     `sram_header->flag` (`[x8, #0x4]`) when `sram_header == NULL` (same A15 LK SRAM sig mismatch).

Fix:
  1. Swap `/lib/modules/mcDrvModule.ko` in `vendor_boot` ramdisk with our WSL2 Clang-19 compiled
     `phase2/out/mcDrvModule.ko` (Trustonic Kinibi `510a`, API v9.0, 100% 6.12.38-android16-5 ABI verified!).
  2. Update `/lib/modules/modules.dep` for `/lib/modules/mcDrvModule.ko:` (no `tnek`/`transsion_tranlog` dep).
  3. Patch `log_store.ko` in TWO places:
       - `.init.text+0x20` (`init_module`): `0xb9409100` -> `0x14000004` (proven in v4/v5)
       - `.text+0x620` (`logstore_reset+0`): `0xb5000062` (`cbnz x2, +0xc`) -> `0xd503201f` (`nop` -> `mov w0, wzr; ret`)
  4. Repack `vendor_boot_612_v6.img` with proven `dtb_v5` (LK + SCP + VCP aligned) and keep `boot_612_v1.img`
     + `dtbo_612_v2.img` + on-device `vendor_dlkm_a` untouched!
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V1_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v1')
V2_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v2')
V5_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v5')
V6_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v6')
WORK = os.path.join(V6_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

NEW_MCDRV = os.path.join(BASE, 'phase2', 'out', 'mcDrvModule.ko')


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
    tb = b'TRAILER!!!\x00'
    thdr = f'070701{0:08x}{0:08x}{0:08x}{0:08x}{1:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(tb):08x}{0:08x}'.encode('ascii')
    out.extend(thdr)
    out.extend(tb)
    while len(out) % 512:
        out.append(0)
    return bytes(out)


def patch_log_store_ko(ko_bytes):
    buf = bytearray(ko_bytes)
    assert buf[:4] == b'\x7fELF' and buf[4] == 2
    e_shoff = struct.unpack_from('<Q', buf, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', buf, 58)
    shs = [struct.unpack_from('<IIQQQQIIQQ', buf, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    shstr = bytes(buf[shs[e_shstrndx][4]:shs[e_shstrndx][4] + shs[e_shstrndx][5]])

    def gs(idx):
        return shstr[idx:shstr.find(b'\x00', idx)].decode('utf-8', errors='replace')

    # Patch 1: init_module (.init.text+0x20)
    init_off = [s for s in shs if gs(s[0]) == '.init.text'][0][4]
    w_18, w_1c, w_20 = struct.unpack_from('<III', buf, init_off + 0x18)
    w_30 = struct.unpack_from('<I', buf, init_off + 0x30)[0]
    assert (w_18, w_1c, w_20, w_30) == (0x90000008, 0xf9400108, 0xb9409100, 0x2a1f03e0)
    struct.pack_into('<I', buf, init_off + 0x20, 0x14000004)
    print(f'  [OK] Patched log_store.ko init_module @ file+0x{init_off + 0x20:x}: 0xb9409100 -> 0x14000004')

    # Patch 2: logstore_reset (.text+0x620): cbnz x2, +0xc -> nop (falls straight into mov w0, wzr; ret)
    text_off = [s for s in shs if gs(s[0]) == '.text'][0][4]
    r0, r1, r2, r3 = struct.unpack_from('<IIII', buf, text_off + 0x620)
    assert (r0, r1, r2, r3) == (0xb5000062, 0x2a1f03e0, 0xd65f03c0, 0xd503233f), \
        f'Unexpected logstore_reset insns: {r0:08x} {r1:08x} {r2:08x} {r3:08x}'
    struct.pack_into('<I', buf, text_off + 0x620, 0xd503201f)
    print(f'  [OK] Patched log_store.ko logstore_reset @ file+0x{text_off + 0x620:x}: 0xb5000062 -> 0xd503201f (nop -> return 0)')
    return bytes(buf)


def wrap_dt_table(fdt_bytes):
    hdr = struct.pack('>8I', 0xd7b7ab1e, 64 + len(fdt_bytes), 32, 32, 1, 32, 2048, 0)
    ent = struct.pack('>8I', len(fdt_bytes), 64, 0, 0, 0, 0, 0, 0)
    return hdr + ent + fdt_bytes


assert os.path.exists(NEW_MCDRV), f'Missing compiled Kinibi 510 module: {NEW_MCDRV}'
new_mcdrv_bytes = open(NEW_MCDRV, 'rb').read()
print(f'=== 1. LOADING COMPILED KINIBI 510 mcDrvModule.ko ({len(new_mcdrv_bytes):,} B) ===')
# Run ABI verifier first!
run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_ko_abi.py'), NEW_MCDRV])
print('  [VERIFIED] verify_ko_abi.py PASSED 100%!')

print('\n=== 2. PATCHING VENDOR RAMDISK CPIO (v1 base -> v6) ===')
v1_cpio_path = os.path.join(V1_DIR, '_work', 'vendor_boot', 'vendor_ramdisk_612.cpio')
entries = parse_cpio(open(v1_cpio_path, 'rb').read())
print(f'  Parsed {len(entries)} CPIO entries from v1 ramdisk')

patched_ls = False
fixed_softdep = False
swapped_mcdrv = False
fixed_dep = False

for e in entries:
    if e['name'] == 'lib/modules/log_store.ko':
        e['body'] = patch_log_store_ko(e['body'])
        patched_ls = True
    elif e['name'] == 'lib/modules/modules.softdep':
        txt = e['body'].decode('utf-8')
        assert 'softdep mt6855_dcm pre:mtk_dcm.ko' in txt
        txt = txt.replace('softdep mt6855_dcm pre:mtk_dcm.ko', 'softdep mt6855_dcm pre: mtk_dcm')
        e['body'] = txt.encode('utf-8')
        fixed_softdep = True
        print('  [OK] Fixed modules.softdep spacing typo')
    elif e['name'] == 'lib/modules/mcDrvModule.ko':
        old_len = len(e['body'])
        e['body'] = new_mcdrv_bytes
        swapped_mcdrv = True
        print(f'  [OK] Swapped lib/modules/mcDrvModule.ko: stock A16 Kinibi 700 ({old_len:,} B) -> compiled Kinibi 510 ({len(new_mcdrv_bytes):,} B)')
    elif e['name'] == 'lib/modules/modules.dep':
        lines = e['body'].decode('utf-8').splitlines(True)
        new_lines = []
        for ln in lines:
            if ln.startswith('/lib/modules/mcDrvModule.ko:'):
                new_lines.append('/lib/modules/mcDrvModule.ko:\n')
                fixed_dep = True
            else:
                new_lines.append(ln)
        e['body'] = ''.join(new_lines).encode('utf-8')
        print('  [OK] Updated modules.dep: /lib/modules/mcDrvModule.ko: (standalone, zero vendor-log deps)')

assert patched_ls and fixed_softdep and swapped_mcdrv and fixed_dep, \
    f'Missing edits: ls={patched_ls} softdep={fixed_softdep} mcdrv={swapped_mcdrv} dep={fixed_dep}'

v6_cpio = build_cpio(entries)
# Round-trip verify CPIO
rt_entries = parse_cpio(v6_cpio)
assert len(rt_entries) == len(entries)
assert [e for e in rt_entries if e['name'] == 'lib/modules/mcDrvModule.ko'][0]['body'] == new_mcdrv_bytes
v6_cpio_path = os.path.join(WORK, 'vendor_ramdisk_612_v6.cpio')
open(v6_cpio_path, 'wb').write(v6_cpio)

v6_lz4_path = os.path.join(WORK, 'vendor_ramdisk_612_v6.lz4')
run_checked([MAGISKBOOT, 'compress=lz4_legacy', v6_cpio_path, v6_lz4_path])
lz4_bytes = open(v6_lz4_path, 'rb').read()
print(f'  Compressed v6 ramdisk (lz4_legacy): {len(v6_cpio):,} -> {len(lz4_bytes):,} B')

print('\n=== 3. PACKING vendor_boot_612_v6.img (v6 ramdisk + proven dtb_v5) ===')
dtb_v5_fdt = open(os.path.join(V5_DIR, '_work', 'dtb_v5.dtb'), 'rb').read()
dtb_v5_wrapped = wrap_dt_table(dtb_v5_fdt)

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
    return b + (b'\x00' * (page_size - rem) if rem else b'')


vb_out = pad_page(header) + pad_page(lz4_bytes) + pad_page(dtb_v5_wrapped) + pad_page(rt_entry) + pad_page(bootconfig_bytes)
vb_v6_path = os.path.join(V6_DIR, 'vendor_boot_612_v6.img')
open(vb_v6_path, 'wb').write(vb_out)
assert len(vb_out) <= 64 * 1024 * 1024

# Verify with magiskboot unpack
verify_dir = os.path.join(WORK, 'verify_vb_v6')
if os.path.exists(verify_dir):
    shutil.rmtree(verify_dir)
os.makedirs(verify_dir)
run_checked([MAGISKBOOT, 'unpack', vb_v6_path], cwd=verify_dir)
print(f'  [VERIFIED] vendor_boot_612_v6.img ({len(vb_out):,} B) unpacked cleanly by magiskboot!')

# Copy unchanged boot + dtbo for clean self-contained bundle
boot_v6 = os.path.join(V6_DIR, 'boot_612_v1.img')
dtbo_v6 = os.path.join(V6_DIR, 'dtbo_612_v2.img')
shutil.copyfile(os.path.join(V1_DIR, 'boot_612_v1.img'), boot_v6)
shutil.copyfile(os.path.join(V2_DIR, 'dtbo_612_v2.img'), dtbo_v6)

manifest = {
    'build': 'phase1_stock612_v6',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v5': [
        'Replaced A16 Kinibi 700a mcDrvModule.ko (API v10.0) with Linux 6.12-compiled Kinibi 510a mcDrvModule.ko (API v9.0) matching on-device A15 tee_a and XOS 15 mcDriverDaemon',
        'Updated vendor_boot/lib/modules/modules.dep for standalone mcDrvModule.ko',
        'Added log_store.ko logstore_reset+0x0 patch (0xb5000062 -> 0xd503201f) to eliminate NULL deref during clean reboot'
    ],
    'files': {
        'boot_612_v1.img': {'size': os.path.getsize(boot_v6), 'sha256': sha256_file(boot_v6)},
        'vendor_boot_612_v6.img': {'size': os.path.getsize(vb_v6_path), 'sha256': sha256_file(vb_v6_path)},
        'dtbo_612_v2.img': {'size': os.path.getsize(dtbo_v6), 'sha256': sha256_file(dtbo_v6)},
        'mcDrvModule.ko': {'size': len(new_mcdrv_bytes), 'sha256': sha256_file(NEW_MCDRV)},
    }
}
open(os.path.join(V6_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print('\n=== PHASE 1 v6 BUILD COMPLETE ===')
print(json.dumps(manifest, indent=2))
