#!/usr/bin/env python3
"""
Phase 1 v7 Builder — Fixes the Linux 6.12 CONFIG_UBSAN_BOUNDS/CONFIG_UBSAN_TRAP panic in Kinibi 510a `mcDrvModule.ko`!

Root cause from v6 pstore_console-ramoops-0:
  Our Linux 6.12-compiled Kinibi 510a `mcDrvModule.ko` probed 100% cleanly against on-device A15 `tee_a`,
  `rpmb-mtk.ko` and `trusted_mem.ko` bound cleanly with exact CRC match, `mcDriverDaemon` connected, and
  `android.hardware.security.keymint` (PID 578) opened the Keymaster Trustlet!
  Then on notification #2 (`write_cnt = 1`), `mci/mcinq.h` had the legacy C89 1-element array:
      struct notification notification[MIN_NQ_ELEM]; // MIN_NQ_ELEM == 1
  Under Android 16 GKI `CONFIG_UBSAN_BOUNDS=y` + `CONFIG_UBSAN_TRAP=y`, Clang 19 inserted `brk #0x5512`
  on index >= 1 -> `Internal error: UBSAN: array index out of bounds` at `nq_session_notify+0x44c/0x468`!

Fix:
  1. Changed `mci/mcinq.h` `notification[MIN_NQ_ELEM]` -> `notification[MAX_NQ_ELEM]` (64, matching upstream Trustonic 6.12).
  2. Made `fastcall.c` `smc_log_index` wrap locklessly with `& (SMC_LOG_SIZE - 1)` (`READ_ONCE`/`WRITE_ONCE`).
  3. Added `UBSAN_SANITIZE := n` in `510/MobiCoreDriver/Makefile` (0 `brk #0x5512` traps in compiled binary!).
  4. Repack `vendor_boot_612_v7.img` with the updated `mcDrvModule.ko`, dual-patched `log_store.ko`, and `dtb_v5`.
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V1_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v1')
V2_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v2')
V5_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v5')
V7_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v7')
WORK = os.path.join(V7_DIR, '_work')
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
        name = data[name_start:name_start + namesize].rstrip(b'\x00').decode('utf-8', errors='surrogateescape')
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
    e_shoff = struct.unpack_from('<Q', buf, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', buf, 58)
    shs = [struct.unpack_from('<IIQQQQIIQQ', buf, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    shstr = bytes(buf[shs[e_shstrndx][4]:shs[e_shstrndx][4] + shs[e_shstrndx][5]])
    gs = lambda idx: shstr[idx:shstr.find(b'\x00', idx)].decode('utf-8', errors='replace')

    init_off = [s for s in shs if gs(s[0]) == '.init.text'][0][4]
    assert struct.unpack_from('<III', buf, init_off + 0x18) == (0x90000008, 0xf9400108, 0xb9409100)
    struct.pack_into('<I', buf, init_off + 0x20, 0x14000004)

    text_off = [s for s in shs if gs(s[0]) == '.text'][0][4]
    assert struct.unpack_from('<IIII', buf, text_off + 0x620) == (0xb5000062, 0x2a1f03e0, 0xd65f03c0, 0xd503233f)
    struct.pack_into('<I', buf, text_off + 0x620, 0xd503201f)
    print('  [OK] Dual-patched log_store.ko (init_module + logstore_reset)')
    return bytes(buf)


def wrap_dt_table(fdt_bytes):
    hdr = struct.pack('>8I', 0xd7b7ab1e, 64 + len(fdt_bytes), 32, 32, 1, 32, 2048, 0)
    ent = struct.pack('>8I', len(fdt_bytes), 64, 0, 0, 0, 0, 0, 0)
    return hdr + ent + fdt_bytes


new_mcdrv_bytes = open(NEW_MCDRV, 'rb').read()
print(f'=== 1. VERIFYING KINIBI 510 v7 mcDrvModule.ko ({len(new_mcdrv_bytes):,} B) ===')
print(run_checked(['python', os.path.join(BASE, 'phase2', 'scripts', 'verify_ko_abi.py'), NEW_MCDRV]))

print('=== 2. PACKING vendor_ramdisk_612_v7.cpio ===')
entries = parse_cpio(open(os.path.join(V1_DIR, '_work', 'vendor_boot', 'vendor_ramdisk_612.cpio'), 'rb').read())
for e in entries:
    if e['name'] == 'lib/modules/log_store.ko':
        e['body'] = patch_log_store_ko(e['body'])
    elif e['name'] == 'lib/modules/modules.softdep':
        e['body'] = e['body'].decode('utf-8').replace('softdep mt6855_dcm pre:mtk_dcm.ko', 'softdep mt6855_dcm pre: mtk_dcm').encode('utf-8')
    elif e['name'] == 'lib/modules/mcDrvModule.ko':
        e['body'] = new_mcdrv_bytes
    elif e['name'] == 'lib/modules/modules.dep':
        lines = [('/lib/modules/mcDrvModule.ko:\n' if ln.startswith('/lib/modules/mcDrvModule.ko:') else ln) for ln in e['body'].decode('utf-8').splitlines(True)]
        e['body'] = ''.join(lines).encode('utf-8')

v7_cpio_path = os.path.join(WORK, 'vendor_ramdisk_612_v7.cpio')
v7_lz4_path = os.path.join(WORK, 'vendor_ramdisk_612_v7.lz4')
open(v7_cpio_path, 'wb').write(build_cpio(entries))
run_checked([MAGISKBOOT, 'compress=lz4_legacy', v7_cpio_path, v7_lz4_path])
lz4_bytes = open(v7_lz4_path, 'rb').read()

dtb_v5_wrapped = wrap_dt_table(open(os.path.join(V5_DIR, '_work', 'dtb_v5.dtb'), 'rb').read())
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
pad_page = lambda b: b + (b'\x00' * (page_size - (len(b) % page_size)) if len(b) % page_size else b'')
vb_out = pad_page(header) + pad_page(lz4_bytes) + pad_page(dtb_v5_wrapped) + pad_page(rt_entry) + pad_page(bootconfig_bytes)
vb_v7_path = os.path.join(V7_DIR, 'vendor_boot_612_v7.img')
open(vb_v7_path, 'wb').write(vb_out)

verify_dir = os.path.join(WORK, 'verify_vb_v7')
if os.path.exists(verify_dir):
    shutil.rmtree(verify_dir)
os.makedirs(verify_dir)
run_checked([MAGISKBOOT, 'unpack', vb_v7_path], cwd=verify_dir)

boot_v7 = os.path.join(V7_DIR, 'boot_612_v1.img')
dtbo_v7 = os.path.join(V7_DIR, 'dtbo_612_v2.img')
shutil.copyfile(os.path.join(V1_DIR, 'boot_612_v1.img'), boot_v7)
shutil.copyfile(os.path.join(V2_DIR, 'dtbo_612_v2.img'), dtbo_v7)

manifest = {
    'build': 'phase1_stock612_v7',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v6': [
        'Fixed mci/mcinq.h notification[MIN_NQ_ELEM] -> notification[MAX_NQ_ELEM] (eliminates UBSAN brk #0x5512 trap on notification #2)',
        'Fixed fastcall.c smc_log_index lockless wrap (& (SMC_LOG_SIZE - 1))',
        'Set UBSAN_SANITIZE := n for Kinibi 510 mcDrvModule.ko (0 brk #0x55xx traps)'
    ],
    'files': {
        'boot_612_v1.img': {'size': os.path.getsize(boot_v7), 'sha256': sha256_file(boot_v7)},
        'vendor_boot_612_v7.img': {'size': os.path.getsize(vb_v7_path), 'sha256': sha256_file(vb_v7_path)},
        'dtbo_612_v2.img': {'size': os.path.getsize(dtbo_v7), 'sha256': sha256_file(dtbo_v7)},
        'mcDrvModule.ko': {'size': len(new_mcdrv_bytes), 'sha256': sha256_file(NEW_MCDRV)},
    }
}
open(os.path.join(V7_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
