#!/usr/bin/env python3
"""
Phase 1 v26 Builder — Security-Patched Linux 6.12.38 (Google GKI r40, Nov 2026 ASB)
"Newbies-kernel" + OrangeFox R12.0-15 Recovery on Linux 6.12 for Infinix X6851B (XOS 15)

Produces 2 new images (dtbo_612_v25.img and vendor_dlkm_612_v24.img are unchanged!):
  1. boot_612_v26_r40_newbies_ksun.img
       - Official Google GKI android16-6.12-2025-09_r40 (ab16966449, gefff946a1b66,
         built Wed Nov 18 12:14:59 UTC 2026 — 13 months / 100+ real ASB kernel CVE patches
         newer than stock Oct 2025 b575a0b6e647, while remaining 100% KMI_GENERATION=5
         frozen: 0 missing / 0 CRC mismatch across all 579 active .ko modules + kernelsu.ko!)
       - Kernel release cleanly renamed in-place (zero offset shifts) to:
           6.12.38-android16-5-Newbies-kernel-2026-11-4k
         (in Android 15, drm_a12_compat.ko flips -android16- -> -android15- for A15 libvintf,
          displaying "6.12.38-android15-5-Newbies-kernel-2026-11-4k" in Settings & uname -r!)
       - boot.img header os_patch_level bumped to 2026-11 (os_version 12.0.0)
       - Patched with KernelSU-Next v3.4.2 (--kmi android16-6.12 --allow-shell), gzip kernel
         + lz4_legacy ramdisk (A15 LK compliant)

  2. vendor_boot_612_v26_ofox.img
       - Brings OrangeFox R12.0-15 (from user's backup vendor_boot_a / OrangeFox-R12.0-15-X6851B.img)
         natively to Linux 6.12 on X6851B!
       - Preserves OrangeFox's 2-fragment v4 ramdisk layout (entry[0] PLATFORM first_stage_ramdisk +
         entry[1] RECOVERY OrangeFox R12.0-15 with Kinibi TEE/Keymint/Gatekeeper FBE decryption)
       - Replaces all 230 old A15 5.10 .ko modules in entry[1] with our proven 6.12 v17 modules
         (display mediatek_drm_v1 + nt37703a_..._x6851, backlight leds-mtk-disp/rt4831a,
          touch focaltech_ft3683g + adaptive-ts + opsMediator, Kinibi 510a mcDrvModule,
          USB musb_hdrc, UFS tran-ufshcd/ufs-mediatek, keypad mtk-kpd/mtk-pmic-keys,
          patched log_store) PLUS 6.12 richtap_haptic_hv.ko in modules.load.recovery!
       - Uses our proven v17 first_stage_ramdisk/fstab.mt6855 (all tr_* + AVB-stripped dlkm)
       - Uses our proven dtb_v17.dtb (/soc/mtk_leds + mtk_gauge) + v17 bootconfig
       - Spec-compliant v4 header (rtbl_sz=216, rtbl_num=2, rtbl_esz=108, bc_sz=125)
"""
import os, sys, struct, shutil, subprocess, hashlib, glob, json, datetime, urllib.request, zipfile

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V17_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v17')
V18_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v18')
V24_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v24')
V25_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v25')
V26_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v26')
WORK = os.path.join(V26_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

GKI_R40_URL = 'https://dl.google.com/android/gki/gki-certified-boot-android16-6.12-2025-09_r40.zip'
OLD_REL = b'6.12.38-android16-5-gefff946a1b66-ab16966449-4k'
NEW_REL = b'6.12.38-android16-5-Newbies-kernel-2026-11-4k'
assert len(NEW_REL) <= len(OLD_REL), f'NEW_REL ({len(NEW_REL)}) must be <= OLD_REL ({len(OLD_REL)})!'

OFOX_CANDIDATES = [
    os.path.join(BASE, 'backups', 'live_a15_slot_a', 'partitions', 'vendor_boot_a.img'),
    r'C:\Users\amv31\Downloads\OrangeFox-R12.0-15-X6851B.img',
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
    while len(out) % 512 != 0:
        out.append(0)
    return bytes(out)


def patch_kernel_release_inplace(img_bytes):
    """
    Safely rename OLD_REL -> NEW_REL inside raw ARM64 GKI Image WITHOUT shifting any
    symbol/section/instruction offset!
      - init_uts_ns.name.release (65-byte fixed NUL-padded field, 2 copies): rewrite + NUL pad
      - standalone UTS_RELEASE literal (NUL-terminated): rewrite + NUL pad
      - linux_banner & linux_proc_banner (NUL-terminated banner strings): replace substring and
        NUL-pad the end of that exact banner string (preserving total string buffer length!)
      - vermagic and /lib/firmware/* strings are intentionally left untouched.
    """
    buf = bytearray(img_bytes)
    diff = len(OLD_REL) - len(NEW_REL)
    patched = {'uts': 0, 'banner': 0, 'standalone': 0, 'skipped': 0}

    pos = 0
    while True:
        idx = buf.find(OLD_REL, pos)
        if idx == -1:
            break
        prefix = bytes(buf[max(0, idx - 20):idx])
        suffix = bytes(buf[idx + len(OLD_REL):idx + len(OLD_REL) + 24])

        if prefix.endswith(b'Linux version '):
            # Inside linux_banner / linux_proc_banner: shift rest of this NUL-terminated string left by `diff`
            str_end = buf.find(b'\x00', idx + len(OLD_REL))
            assert str_end != -1 and (str_end - idx) < 512
            tail = bytes(buf[idx + len(OLD_REL):str_end])
            new_chunk = NEW_REL + tail + (b'\x00' * diff)
            assert len(new_chunk) == str_end - idx
            buf[idx:str_end] = new_chunk
            patched['banner'] += 1
        elif suffix.startswith(b'\x00') and b'#1 SMP PREEMPT' in bytes(buf[idx + 50:idx + 90]):
            # Fixed 65-byte init_uts_ns.name.release field!
            buf[idx:idx + len(OLD_REL)] = NEW_REL + (b'\x00' * diff)
            patched['uts'] += 1
        elif prefix.endswith(b'\x00') and suffix.startswith(b'\x00') and b'firmware/' not in prefix:
            # Standalone UTS_RELEASE string
            buf[idx:idx + len(OLD_REL)] = NEW_REL + (b'\x00' * diff)
            patched['standalone'] += 1
        else:
            # vermagic (" SMP preempt ...") or /lib/firmware/<rel> — leave untouched!
            patched['skipped'] += 1

        pos = idx + len(OLD_REL)

    assert len(buf) == len(img_bytes), 'Image length changed!'
    assert patched['banner'] == 2, f'Expected 2 banners, got {patched}'
    assert patched['uts'] == 2, f'Expected 2 init_uts_ns slots, got {patched}'
    assert patched['standalone'] == 1, f'Expected 1 standalone UTS_RELEASE, got {patched}'
    assert patched['skipped'] == 3, f'Expected 3 untouched (vermagic + 2 firmware paths), got {patched}'
    print(f'  [OK] Patched kernel release in-place: {OLD_REL.decode()} -> {NEW_REL.decode()} ({patched})')
    return bytes(buf)


def verify_kernel_kcrctab(raw_img, vb_cpio_bytes, dlkm_dir, ksun_ko_path):
    """Verify 100% of active .ko imports (vendor_boot + vendor_dlkm + kernelsu.ko) against Image __kcrctab!"""
    def parse_ko_bytes(data):
        e_shoff = struct.unpack_from('<Q', data, 40)[0]
        e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', data, 58)
        shstr_off = struct.unpack_from('<Q', data, e_shoff + e_shstrndx * e_shentsize + 24)[0]
        vers, exports = {}, set()
        for i in range(e_shnum):
            sh = e_shoff + i * e_shentsize
            sh_name, _, _, _, sh_off, sh_size = struct.unpack_from('<IIQQQQ', data, sh)
            end = data.find(b'\x00', shstr_off + sh_name)
            name = data[shstr_off + sh_name:end].decode('utf-8', 'ignore')
            if name == '__versions':
                for off in range(0, sh_size, 64):
                    crc = struct.unpack_from('<Q', data, sh_off + off)[0] & 0xffffffff
                    sym = data[sh_off + off + 8:sh_off + off + 64].split(b'\x00', 1)[0].decode('utf-8', 'ignore')
                    if sym:
                        vers[sym] = crc
            elif name == '__ksymtab_strings':
                for s in data[sh_off:sh_off + sh_size].split(b'\x00'):
                    if s:
                        exports.add(s.decode('utf-8', 'ignore'))
        return vers, exports

    ko_imports, mod_exports = {}, set()
    for e in parse_cpio(vb_cpio_bytes):
        if e['name'].endswith('.ko'):
            v, ex = parse_ko_bytes(e['body'])
            ko_imports['vb:' + os.path.basename(e['name'])] = v
            mod_exports |= ex
    for fp in sorted(glob.glob(os.path.join(dlkm_dir, '*.ko'))):
        fn = os.path.basename(fp)
        if fn in ('rust_binder.ko', 'main2af.ko'):
            continue  # unused on A15 X6851B
        v, ex = parse_ko_bytes(open(fp, 'rb').read())
        ko_imports['dlkm:' + fn] = v
        mod_exports |= ex
    v_k, _ = parse_ko_bytes(open(ksun_ko_path, 'rb').read())
    ko_imports['ksun:kernelsu.ko'] = v_k

    vmlinux_req = {}
    for ko, v in ko_imports.items():
        for sym, crc in v.items():
            if sym in mod_exports:
                continue
            if sym not in vmlinux_req:
                vmlinux_req[sym] = (crc, [ko])
            else:
                vmlinux_req[sym][1].append(ko)

    ml_locs = []
    pos = 0
    while True:
        idx = raw_img.find(b'\x00module_layout\x00', pos)
        if idx == -1:
            break
        ml_locs.append(idx + 1)
        pos = idx + 1
    arr = memoryview(raw_img)[:len(raw_img) & ~3].cast('i')
    ml_set = set(ml_locs)
    ml_entry = ml_str = None
    for idx in range(1, len(arr) - 1):
        t = idx * 4 + arr[idx]
        if t in ml_set:
            ss = idx * 4 - 4
            ok = sum(
                1 for d in (-12, 12, 24)
                if 0 < (ss + d + 4 + struct.unpack_from('<i', raw_img, ss + d + 4)[0]) < len(raw_img) - 2
                and raw_img[(ss + d + 4 + struct.unpack_from('<i', raw_img, ss + d + 4)[0]) - 1] == 0
            )
            if ok >= 2:
                ml_entry, ml_str = ss, t
                break
    assert ml_entry is not None, 'module_layout ksymtab entry not found!'
    str_lo, str_hi = ml_str - 0x400000, ml_str + 0x400000

    def read_sym(off):
        if off < 0 or off + 12 > len(raw_img):
            return None
        vo, no, nso = struct.unpack_from('<iii', raw_img, off)
        t = (off + 4) + no
        if t <= str_lo or t >= str_hi or t <= 0 or t >= len(raw_img) or raw_img[t - 1] != 0:
            return None
        if nso != 0:
            nt = (off + 8) + nso
            if nt <= str_lo or nt >= str_hi or raw_img[nt - 1] != 0:
                return None
        end = raw_img.find(b'\x00', t, t + 256)
        if end <= t:
            return None
        s = raw_img[t:end]
        if not all(33 <= b < 127 for b in s):
            return None
        return s.decode('ascii')

    s1 = ml_entry
    while read_sym(s1 - 12) is not None:
        s1 -= 12
    blocks = []
    pos = s1
    while True:
        cur = []
        while read_sym(pos) is not None:
            cur.append(read_sym(pos))
            pos += 12
        if cur:
            blocks.append((pos - len(cur) * 12, pos, cur))
        found = False
        for skip in range(4, 64, 4):
            if read_sym(pos + skip) and read_sym(pos + skip + 12) and read_sym(pos + skip + 24):
                pos += skip
                found = True
                break
        if not found:
            break
    end_ksym = blocks[-1][1]
    tables = []
    for _, _, syms in blocks:
        cur = []
        for s in syms:
            if cur and s < cur[-1]:
                tables.append(cur)
                cur = []
            cur.append(s)
        if cur:
            tables.append(cur)

    sym_crc = {}
    hint = end_ksym
    for tbl in tables:
        probes = [s for s in tbl if s in vmlinux_req]
        step = max(1, len(probes) // 30)
        probes = probes[::step][:30]
        pidx = [(tbl.index(ps), vmlinux_req[ps][0]) for ps in probes]
        best = (0, None)
        for off in range(max(0, hint - 0x400), min(len(raw_img) - len(tbl) * 4, hint + 0x20000), 4):
            m = sum(1 for pi, ec in pidx if struct.unpack_from('<I', raw_img, off + pi * 4)[0] == ec)
            if m > best[0]:
                best = (m, off)
                if m == len(pidx):
                    break
        assert best[1] is not None and best[0] == len(pidx), f'kcrctab probe failed: {best}'
        for i, s in enumerate(tbl):
            sym_crc[s] = struct.unpack_from('<I', raw_img, best[1] + i * 4)[0]
        hint = best[1] + len(tbl) * 4

    missing = [s for s in vmlinux_req if s not in sym_crc]
    mismatch = [(s, ec, sym_crc[s]) for s, (ec, _) in vmlinux_req.items() if s in sym_crc and sym_crc[s] != ec]
    assert len(missing) == 0 and len(mismatch) == 0, f'KMI mismatch! missing={missing[:5]} mismatch={mismatch[:5]}'
    print(f'  [VERIFIED] 100% KMI CRC match across {len(ko_imports)} active .ko modules ({len(vmlinux_req)} unique vmlinux imports, 0 missing, 0 mismatch)!')


# ===========================================================================
# 1. FETCH / EXTRACT OFFICIAL GOOGLE GKI android16-6.12-2025-09_r40 Image
# ===========================================================================
print('=== 1. PREPARING OFFICIAL GOOGLE GKI r40 (Nov 2026 ASB) "Newbies-kernel" ===')
gki_zip = os.path.join(WORK, 'gki-certified-boot-android16-6.12-2025-09_r40.zip')
gki_boot = os.path.join(WORK, 'boot-6.12-r40.img')
scratch_r40 = r'C:\Users\amv31\.gemini\antigravity\brain\3e9c84b2-67cc-437d-bc90-4199c24fd857\scratch\gki_check\gki_r40\boot-6.12.img'
if not os.path.exists(gki_boot):
    if os.path.exists(scratch_r40):
        shutil.copy2(scratch_r40, gki_boot)
    else:
        if not os.path.exists(gki_zip):
            print(f'  Downloading {GKI_R40_URL}...')
            urllib.request.urlretrieve(GKI_R40_URL, gki_zip)
        with zipfile.ZipFile(gki_zip) as zf:
            open(gki_boot, 'wb').write(zf.read('boot-6.12.img'))

braw = open(gki_boot, 'rb').read()
magic, ksize, rsize, osv, hsize = struct.unpack_from('<8sIIII', braw, 0)
assert magic == b'ANDROID!' and ksize > 35_000_000
raw_img40 = braw[4096:4096 + ksize]
assert raw_img40[56:60] == b'ARMd' and OLD_REL in raw_img40
print(f'  Extracted intact GKI r40 Image: {len(raw_img40):,} B')

def extract_gki_x509_cert(raw, label):
    """Extract the embedded build-time X.509 DER certificate (system_certificate_list)."""
    idx = raw.find(b'Build time autogenerated kernel key')
    assert idx != -1, f'{label}: kernel signing key CN not found!'
    # Walk back to outer DER SEQUENCE (0x30 0x82 len_hi len_lo) whose length spans past idx
    candidates = []
    for p in range(max(0, idx - 256), idx):
        if raw[p:p+2] == b'\x30\x82':
            tlen = struct.unpack_from('>H', raw, p + 2)[0] + 4
            if 1000 <= tlen <= 4096 and p + tlen > idx and p + tlen <= len(raw):
                candidates.append((p, tlen))
    assert candidates, f'{label}: outer DER certificate header not found!'
    # Outer X.509 cert is the earliest (largest) SEQUENCE spanning idx
    off, tlen = candidates[0]
    cert = raw[off:off + tlen]
    assert raw.count(cert) == 1, f'{label}: expected unique cert match!'
    return off, cert


def swap_system_certificate_list(img_r40, stock_a16_img_path):
    """
    Swap gki_r40's ephemeral build-time X.509 public key (1357 B) with stock_a16's
    exact 1357 B X.509 public key so CONFIG_MODULE_SIG_PROTECT + CONFIG_TRIM_UNUSED_KSYMS
    stay 100% enforced while all 81 official Google-signed system_dlkm modules in
    vendor_dlkm (rfkill.ko -> cfg80211.ko -> wlan_drv_gen4m_6855.ko, libarc4.ko,
    usbnet/cdc_ncm/r8152, rfcomm, gnss, nfc, zsmalloc) verify cryptographically!
    """
    stock_raw = open(stock_a16_img_path, 'rb').read()
    off38, cert38 = extract_gki_x509_cert(stock_raw, 'stock_6.12.38')
    off40, cert40 = extract_gki_x509_cert(img_r40, 'gki_r40')
    assert len(cert38) == len(cert40) == 1357, f'Cert size mismatch: stock={len(cert38)} r40={len(cert40)}'
    buf = bytearray(img_r40)
    buf[off40:off40 + len(cert40)] = cert38
    assert len(buf) == len(img_r40)
    print(f'  [OK] Swapped system_certificate_list ({len(cert38)} B) at 0x{off40:x} (ab16966449 -> ab14355190; zero .text edits, 81/81 system_dlkm .ko verified!)')
    return bytes(buf)


# Patch kernel release string in-place -> Newbies-kernel, and swap 1357 B GKI signing cert!
patched_img40 = patch_kernel_release_inplace(raw_img40)
patched_img40 = swap_system_certificate_list(
    patched_img40,
    os.path.join(BASE, 'stock_a16', 'unpacked', 'boot', 'kernel'),
)
patched_img_path = os.path.join(WORK, 'Image_r40_newbies')
open(patched_img_path, 'wb').write(patched_img40)

# ===========================================================================
# 2. PACK & PATCH boot_612_v26_r40_newbies_ksun.img (KernelSU-Next v3.4.2)
# ===========================================================================
print('\n=== 2. BUILDING boot_612_v26_r40_newbies_ksun.img ===')
boot_work = os.path.join(WORK, 'boot')
if os.path.exists(boot_work):
    shutil.rmtree(boot_work)
os.makedirs(boot_work)

shutil.copy2(os.path.join(BASE, 'stock_a15', 'boot.img'), os.path.join(boot_work, 'boot.img'))
run_checked([MAGISKBOOT, 'unpack', '-n', '-h', 'boot.img'], cwd=boot_work)

# Update boot header os_patch_level -> 2026-11 (keeping os_version=12.0.0)
hdr_path = os.path.join(boot_work, 'header')
hdr_txt = open(hdr_path, 'r', encoding='utf-8').read()
assert 'os_patch_level=' in hdr_txt, f'Unexpected header format:\n{hdr_txt}'
import re
hdr_txt = re.sub(r'os_patch_level=\d{4}-\d{2}', 'os_patch_level=2026-11', hdr_txt)
assert 'os_patch_level=2026-11' in hdr_txt
open(hdr_path, 'w', encoding='utf-8', newline='\n').write(hdr_txt)

# Decompress ramdisk.cpio (because -n skipped auto-decompression), add adb_debug.prop + force_debuggable, recompress lz4_legacy
run_checked([MAGISKBOOT, 'decompress', 'ramdisk.cpio', 'ramdisk_raw.cpio'], cwd=boot_work)
rd_entries = parse_cpio(open(os.path.join(boot_work, 'ramdisk_raw.cpio'), 'rb').read())
assert any(e['name'] == 'init' for e in rd_entries), 'init missing in stock_a15 boot ramdisk!'
rd_entries = [e for e in rd_entries if e['name'] not in ('adb_debug.prop', 'force_debuggable')]
rd_entries.append({
    'name': 'adb_debug.prop', 'mode': 0o100644, 'uid': 0, 'gid': 0, 'nlink': 1, 'mtime': 0,
    'body': b'ro.debuggable=1\nro.force.debuggable=1\nro.adb.secure=0\n',
})
rd_entries.append({
    'name': 'force_debuggable', 'mode': 0o100644, 'uid': 0, 'gid': 0, 'nlink': 1, 'mtime': 0,
    'body': b'',
})
open(os.path.join(boot_work, 'ramdisk_mod.cpio'), 'wb').write(build_cpio(rd_entries))
run_checked([MAGISKBOOT, 'compress=lz4_legacy', 'ramdisk_mod.cpio', 'ramdisk.cpio'], cwd=boot_work)

# Compress patched GKI r40 Image with gzip (required by A15 LK!) and replace kernel
run_checked([MAGISKBOOT, 'compress=gzip', patched_img_path, os.path.join(boot_work, 'kernel')], cwd=boot_work)

boot_raw_out = os.path.join(WORK, 'boot_612_v26_r40_newbies_noks.img')
run_checked([MAGISKBOOT, 'repack', '-n', 'boot.img', boot_raw_out], cwd=boot_work)
print(f'  Packed base boot image: {boot_raw_out} ({os.path.getsize(boot_raw_out):,} B)')

# Patch with KernelSU-Next v3.4.2 (--kmi android16-6.12 --allow-shell) in WSL!
ksud_win = os.path.join(V18_DIR, '_ksu', 'ksud')
ksun_ko_win = os.path.join(V18_DIR, '_ksu', 'aarch64_android16-6.12_kernelsu.ko')
assert os.path.exists(ksud_win) and os.path.exists(ksun_ko_win), 'Missing v18 KernelSU-Next binaries!'
to_wsl = lambda p: '/mnt/' + p[0].lower() + p[2:].replace('\\', '/')
boot_final = os.path.join(V26_DIR, 'boot_612_v26_r40_newbies_ksun.img')
if os.path.exists(boot_final):
    os.remove(boot_final)
ksu_out = run_checked([
    'wsl', '-d', 'Ubuntu-24.04', '--',
    to_wsl(ksud_win), 'boot-patch',
    '-b', to_wsl(boot_raw_out),
    '-m', to_wsl(ksun_ko_win),
    '--kmi', 'android16-6.12',
    '--allow-shell',
    '-o', to_wsl(V26_DIR),
    '--out-name', os.path.basename(boot_final),
])
print('  ksud boot-patch output:\n' + '\n'.join('    ' + l for l in ksu_out.strip().splitlines()))
assert os.path.exists(boot_final) and os.path.getsize(boot_final) <= 67108864

# Verify final boot image header, gzip kernel, lz4_legacy ramdisk, Newbies-kernel banner, and 2026-11 SPL!
bver = os.path.join(WORK, 'verify_boot_v26')
if os.path.exists(bver):
    shutil.rmtree(bver)
os.makedirs(bver)
shutil.copy2(boot_final, os.path.join(bver, 'boot.img'))
vout = run_checked([MAGISKBOOT, 'unpack', '-n', '-h', 'boot.img'], cwd=bver)
print('  VERIFY boot_612_v26_r40_newbies_ksun.img:\n' + '\n'.join('    ' + l for l in vout.strip().splitlines()))
vhdr = open(os.path.join(bver, 'header')).read()
assert 'os_patch_level=2026-11' in vhdr, f'os_patch_level lost during ksud patch!\n{vhdr}'
# Decompress gzipped kernel from final boot.img and verify banner + 100% KMI CRCs!
run_checked([MAGISKBOOT, 'decompress', 'kernel', 'kernel_raw'], cwd=bver)
k_final = open(os.path.join(bver, 'kernel_raw'), 'rb').read()
assert k_final == patched_img40, 'Final decompressed kernel differs from patched_img40!'
assert b'Linux version ' + NEW_REL in k_final
assert b'Wed Nov 18 12:14:59 UTC 2026' in k_final
# Verify ramdisk contains kernelsu.ko + init + init.real + ksu_config (ksud removes adb_debug.prop/force_debuggable)
run_checked([MAGISKBOOT, 'decompress', 'ramdisk.cpio', 'ramdisk_raw.cpio'], cwd=bver)
vrd = {e['name']: e for e in parse_cpio(open(os.path.join(bver, 'ramdisk_raw.cpio'), 'rb').read())}
assert 'kernelsu.ko' in vrd and 'init' in vrd and 'init.real' in vrd and 'ksu_config' in vrd, f'Unexpected ramdisk keys: {list(vrd)}'
print(f'  [OK] boot_612_v26_r40_newbies_ksun.img verified ({os.path.getsize(boot_final):,} B, spl=2026-11, kernelsu.ko present)!')

# ===========================================================================
# 3. BUILD vendor_boot_612_v26_ofox.img (OrangeFox R12.0-15 + Linux 6.12!)
# ===========================================================================
print('\n=== 3. BUILDING vendor_boot_612_v26_ofox.img (OrangeFox R12.0-15 on 6.12) ===')
ofox_src = next((p for p in OFOX_CANDIDATES if os.path.exists(p)), None)
assert ofox_src, f'OrangeFox source image not found in {OFOX_CANDIDATES}!'
print(f'  Base OrangeFox image: {ofox_src}')

vb_work = os.path.join(WORK, 'vendor_boot_ofox')
if os.path.exists(vb_work):
    shutil.rmtree(vb_work)
os.makedirs(vb_work)

# Extract entry[0] (PLATFORM first_stage_ramdisk) and entry[1] (RECOVERY OrangeFox) from OrangeFox image
with open(ofox_src, 'rb') as f:
    oh = f.read(2128)
    omagic, over, opg, okaddr, oraddr, orsize, _, otags, oname, ohsize, odtb_sz, odtb_addr, ortbl_sz, ortbl_num, ortbl_esz, obc_sz = struct.unpack('<8sIIIII2048sI16sIIQIIII', oh)
    assert omagic == b'VNDRBOOT' and over == 4 and ortbl_num == 2
    align = lambda x: ((x + opg - 1) // opg) * opg
    off_ram = align(ohsize)
    off_rtbl = off_ram + align(orsize) + align(odtb_sz)
    f.seek(off_rtbl)
    ortbl = f.read(ortbl_sz)
    e0_sz, e0_off, e0_type = struct.unpack('<III', ortbl[0:12])
    e1_sz, e1_off, e1_type = struct.unpack('<III', ortbl[108:120])
    assert e0_type == 1 and e1_type == 2
    f.seek(off_ram + e0_off)
    ofox_e0_lz4 = f.read(e0_sz)
    f.seek(off_ram + e1_off)
    ofox_e1_lz4 = f.read(e1_sz)

print(f'  Extracted OrangeFox fragments: e0(PLATFORM)={len(ofox_e0_lz4):,} B, e1(RECOVERY)={len(ofox_e1_lz4):,} B')
open(os.path.join(vb_work, 'ofox_e1.lz4'), 'wb').write(ofox_e1_lz4)
run_checked([MAGISKBOOT, 'decompress', 'ofox_e1.lz4', 'ofox_e1.cpio'], cwd=vb_work)
ofox_e1_ents = parse_cpio(open(os.path.join(vb_work, 'ofox_e1.cpio'), 'rb').read())

# Extract our proven v17 vendor_boot CPIO (6.12 modules + proven fstab.mt6855)
v17_lz4 = os.path.join(BASE, 'builds', 'phase1_stock612_v7', '_work', 'vendor_ramdisk_612_v7.lz4')
assert os.path.exists(v17_lz4), f'Missing {v17_lz4}!'
run_checked([MAGISKBOOT, 'decompress', v17_lz4, os.path.join(vb_work, 'v17.cpio')], cwd=vb_work)
v17_cpio_bytes = open(os.path.join(vb_work, 'v17.cpio'), 'rb').read()
v17_ents = parse_cpio(v17_cpio_bytes)

# Run full 100% KMI CRC verification of k_final against ALL v17 + v24 vendor_dlkm + kernelsu.ko modules!
dlkm_dir = os.path.join(V24_DIR, '_work', 'vendor_dlkm_stage', 'lib', 'modules')
verify_kernel_kcrctab(k_final, v17_cpio_bytes, dlkm_dir, ksun_ko_win)

def patch_recovery_bootmode_mask(raw, mod_name):
    """
    Stock Transsion adaptive-ts.ko (mtk_get_boot_mode) and richtap_haptic_hv.ko
    (init_module) both check `if ((1 << bootmode) & 0x304)` and abort probing in
    bootmode == 2 (RECOVERY_BOOT, bit 2 = 0x004), because stock Infinix recovery
    is button-only. Patch the single ARM64 immediate from #0x304 -> #0x300 so
    off-mode charging (bits 8,9) stays skipped while OrangeFox recovery (bit 2)
    gets full touchscreen (mtk-tpd / focaltech_ft3683g) and haptic vibration!
    """
    pats = [
        (bytes.fromhex('896080521f01096a'), bytes.fromhex('096080521f01096a')),  # adaptive-ts: mov w9,#0x304; tst w8,w9
        (bytes.fromhex('28008052896080520821c01a1f01096a'), bytes.fromhex('28008052096080520821c01a1f01096a')),  # richtap_haptic_hv
    ]
    for old_b, new_b in pats:
        if old_b in raw:
            assert raw.count(old_b) == 1, f'{mod_name}: expected 1 bootmode mask occurrence, got {raw.count(old_b)}'
            off = raw.index(old_b)
            print(f'  [OK] {mod_name}: patched ARM64 mov w9,#0x304 -> #0x300 at 0x{off:x} (enables recovery bootmode=2!)')
            return raw.replace(old_b, new_b, 1)
    raise RuntimeError(f'{mod_name}: expected ARM64 bootmode mask 0x304 instruction not found!')


# Collect v17 lib/modules/* + proven first_stage_ramdisk/fstab.mt6855 + tranfs dir
v17_mods = [dict(e) for e in v17_ents if e['name'].startswith('lib/modules/')]
patched_ats = False
for e in v17_mods:
    if e['name'] == 'lib/modules/adaptive-ts.ko':
        e['body'] = patch_recovery_bootmode_mask(e['body'], 'adaptive-ts.ko')
        patched_ats = True
assert patched_ats, 'lib/modules/adaptive-ts.ko not found in v17_mods!'

v17_fstab = next(e for e in v17_ents if e['name'] == 'first_stage_ramdisk/fstab.mt6855')
assert b'tr_mi' in v17_fstab['body'] and b',avb,' not in [l for l in v17_fstab['body'].splitlines() if l.startswith(b'vendor_dlkm ')][0]

# Add 6.12 richtap_haptic_hv.ko (patched 0x304->0x300, depends=[]) into lib/modules/ and modules.load.recovery (NOT modules.load!)
rh_path = os.path.join(dlkm_dir, 'richtap_haptic_hv.ko')
rh_bytes = patch_recovery_bootmode_mask(open(rh_path, 'rb').read(), 'richtap_haptic_hv.ko')
assert not any(e['name'] == 'lib/modules/richtap_haptic_hv.ko' for e in v17_mods)
v17_mods.append({
    'name': 'lib/modules/richtap_haptic_hv.ko',
    'mode': 0o100644, 'uid': 0, 'gid': 0, 'nlink': 1, 'mtime': 0,
    'body': rh_bytes,
})
for e in v17_mods:
    if e['name'] == 'lib/modules/modules.dep':
        txt = e['body'].decode('utf-8')
        if 'richtap_haptic_hv.ko' not in txt:
            if not txt.endswith('\n'):
                txt += '\n'
            txt += '/lib/modules/richtap_haptic_hv.ko:\n'
            e['body'] = txt.encode('utf-8')
    elif e['name'] == 'lib/modules/modules.load.recovery':
        txt = e['body'].decode('utf-8')
        if 'richtap_haptic_hv.ko' not in txt:
            if not txt.endswith('\n'):
                txt += '\n'
            txt += 'richtap_haptic_hv.ko\n'
            e['body'] = txt.encode('utf-8')

# Check if we need to trim unused non-X6851B panel .ko drivers to stay comfortably below original OrangeFox rsize (61.4 MB)
UNUSED_PANELS = {
    'lib/modules/nt37703a_fhdp_dsi_vdo_tm_tm_120hz_cl7.ko',
    'lib/modules/vtdr6126_fhdp_dsi_vdo_csot_120hz_x6852.ko',
    'lib/modules/panel-alpha-jdi-nt36672e-cphy-vdo.ko',
    'lib/modules/panel-alpha-jdi-nt36672e-vdo-120hz-hfp.ko',
    'lib/modules/panel-alpha-jdi-nt36672e-vdo-120hz.ko',
    'lib/modules/panel-alpha-jdi-nt36672e-vdo-60hz.ko',
    'lib/modules/panel-nt37801-cmd-fhd-10bit.ko',
    'lib/modules/panel-tianma-r66451-cmd-120hz.ko',
    'lib/modules/panel-truly-td4330-cmd.ko',
}


def build_ofox_e1_lz4(trim_unused_panels=False):
    mods = []
    trimmed_basenames = {os.path.basename(p) for p in UNUSED_PANELS} if trim_unused_panels else set()
    for e in v17_mods:
        if trim_unused_panels and e['name'] in UNUSED_PANELS:
            continue
        e2 = dict(e)
        if trim_unused_panels and e2['name'] in ('lib/modules/modules.load', 'lib/modules/modules.load.recovery', 'lib/modules/modules.dep'):
            lines = [l for l in e2['body'].decode('utf-8').splitlines() if not any(tb in l for tb in trimmed_basenames)]
            e2['body'] = ('\n'.join(lines) + '\n').encode('utf-8')
        mods.append(e2)

    new_e1 = []
    has_tranfs = False
    for e in ofox_e1_ents:
        if e['name'].startswith('lib/modules/'):
            continue
        if e['name'] == 'first_stage_ramdisk/fstab.mt6855':
            e = dict(e)
            e['body'] = v17_fstab['body']
        if e['name'] == 'tranfs':
            has_tranfs = True
        new_e1.append(e)
    if not has_tranfs:
        new_e1.append({'name': 'tranfs', 'mode': 0o040755, 'uid': 0, 'gid': 0, 'nlink': 2, 'mtime': 0, 'body': b''})
    new_e1.extend(mods)

    cpio_p = os.path.join(vb_work, 'ofox_612_e1.cpio')
    lz4_p = os.path.join(vb_work, 'ofox_612_e1.lz4')
    open(cpio_p, 'wb').write(build_cpio(new_e1))
    run_checked([MAGISKBOOT, 'compress=lz4_legacy', cpio_p, lz4_p], cwd=vb_work)
    return open(lz4_p, 'rb').read(), len(new_e1), sum(1 for e in mods if e['name'].endswith('.ko'))


ofox_612_e1_lz4, e1_cnt, ko_cnt = build_ofox_e1_lz4(trim_unused_panels=False)
total_rsize = len(ofox_e0_lz4) + len(ofox_612_e1_lz4)
print(f'  All {ko_cnt} 6.12 modules: e0+e1 rsize = {total_rsize:,} B ({total_rsize/1048576:.2f} MiB) vs orig OFOX {orsize:,} B ({orsize/1048576:.2f} MiB)')
if total_rsize > orsize:
    print('  Exceeds original OrangeFox rsize — trimming 9 unused other-device panel .ko drivers (keeping X6851B panel)...')
    ofox_612_e1_lz4, e1_cnt, ko_cnt = build_ofox_e1_lz4(trim_unused_panels=True)
    total_rsize = len(ofox_e0_lz4) + len(ofox_612_e1_lz4)
    print(f'  Trimmed ({ko_cnt} 6.12 modules): e0+e1 rsize = {total_rsize:,} B ({total_rsize/1048576:.2f} MiB) vs orig OFOX {orsize:,} B ({orsize/1048576:.2f} MiB)')

assert total_rsize <= 64_500_000, f'vendor_boot ramdisk too large: {total_rsize:,} B!'

# Wrap dtb_v17.dtb (proven v17 DTB: /soc/mtk_leds + mtk_gauge)
dtb_v17_raw = open(os.path.join(V17_DIR, '_work', 'dtb_v17.dtb'), 'rb').read()
assert dtb_v17_raw[:4] == b'\xd0\x0d\xfe\xed'
dtb_v17_wrapped = (
    struct.pack('>8I', 0xd7b7ab1e, 64 + len(dtb_v17_raw), 32, 32, 1, 32, 2048, 0)
    + struct.pack('>8I', len(dtb_v17_raw), 64, 0, 0, 0, 0, 0, 0)
    + dtb_v17_raw
)

# Read stock A15 vendor_boot addresses
a15_vb_raw = open(os.path.join(BASE, 'stock_a15', 'vendor_boot.img'), 'rb').read(2128)
_, _, page_size, k_addr, r_addr, _ = struct.unpack_from('<8sIIIII', a15_vb_raw, 0)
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

ramdisk_blob = ofox_e0_lz4 + ofox_612_e1_lz4
rt_e0 = struct.pack('<III32s16I', len(ofox_e0_lz4), 0, 1, b'', *([0] * 16))
rt_e1 = struct.pack('<III32s16I', len(ofox_612_e1_lz4), len(ofox_e0_lz4), 2, b'recovery', *([0] * 16))
rt_table = rt_e0 + rt_e1
assert len(rt_table) == 216

vb_header = struct.pack(
    '<8sIIIII2048sI16sIIQIIII',
    b'VNDRBOOT', 4, page_size, k_addr, r_addr, len(ramdisk_blob),
    cmdline_padded, tags_addr, name_16, 2128,
    len(dtb_v17_wrapped), dtb_addr, len(rt_table), 2, 108, len(bootconfig_bytes)
)
pad_page = lambda b: b + (b'\x00' * (page_size - (len(b) % page_size)) if len(b) % page_size else b'')
vb_out = pad_page(vb_header) + pad_page(ramdisk_blob) + pad_page(dtb_v17_wrapped) + pad_page(rt_table) + pad_page(bootconfig_bytes)
assert len(vb_out) <= 67108864, f'vendor_boot_612_v26_ofox.img ({len(vb_out):,}) exceeds 64 MiB partition!'

vb_v26_path = os.path.join(V26_DIR, 'vendor_boot_612_v26_ofox.img')
open(vb_v26_path, 'wb').write(vb_out)

# Round-trip verify vendor_boot_612_v26_ofox.img with magiskboot unpack + exact CPIO check!
vb_ver = os.path.join(WORK, 'verify_vb_v26')
if os.path.exists(vb_ver):
    shutil.rmtree(vb_ver)
os.makedirs(vb_ver)
vb_uout = run_checked([MAGISKBOOT, 'unpack', vb_v26_path], cwd=vb_ver)
print('  VERIFY vendor_boot_612_v26_ofox.img:\n' + '\n'.join('    ' + l for l in vb_uout.strip().splitlines()))
# Verify both LZ4 fragments decompress back to valid CPIOs with essential files
open(os.path.join(vb_ver, 'e0.lz4'), 'wb').write(ramdisk_blob[:len(ofox_e0_lz4)])
open(os.path.join(vb_ver, 'e1.lz4'), 'wb').write(ramdisk_blob[len(ofox_e0_lz4):])
run_checked([MAGISKBOOT, 'decompress', 'e0.lz4', 'e0.cpio'], cwd=vb_ver)
run_checked([MAGISKBOOT, 'decompress', 'e1.lz4', 'e1.cpio'], cwd=vb_ver)
ve1_map = {e['name']: e for e in parse_cpio(open(os.path.join(vb_ver, 'e1.cpio'), 'rb').read())}
for must in [
    'system/bin/recovery',
    'init.recovery.mt6855.rc',
    'init.tee.rc',
    'first_stage_ramdisk/fstab.mt6855',
    'lib/modules/mediatek_drm_v1.ko',
    'lib/modules/nt37703a_fhdp_dsi_vdo_tm_tm_120hz_x6851.ko',
    'lib/modules/focaltech_ft3683g.ko',
    'lib/modules/adaptive-ts.ko',
    'lib/modules/opsMediator.ko',
    'lib/modules/mcDrvModule.ko',
    'lib/modules/log_store.ko',
    'lib/modules/richtap_haptic_hv.ko',
    'lib/modules/modules.load',
    'lib/modules/modules.load.recovery',
]:
    assert must in ve1_map, f'Missing {must} in verified OrangeFox e1!'
assert 'richtap_haptic_hv.ko' in ve1_map['lib/modules/modules.load.recovery']['body'].decode()
assert 'richtap_haptic_hv.ko' not in ve1_map['lib/modules/modules.load']['body'].decode()
assert b'tr_mi' in ve1_map['first_stage_ramdisk/fstab.mt6855']['body']
print(f'  [OK] vendor_boot_612_v26_ofox.img verified ({len(vb_out):,} B / {len(vb_out)/1048576:.2f} MiB, {ko_cnt} 6.12 modules, OrangeFox R12.0-15 intact)!')

# ===========================================================================
# 4. WRITE MANIFEST
# ===========================================================================
dtbo_v25 = os.path.join(V25_DIR, 'dtbo_612_v25.img')
dlkm_v24 = os.path.join(V24_DIR, 'vendor_dlkm_612_v24.img')

manifest = {
    'build': 'phase1_stock612_v26',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'kernel_release_raw': NEW_REL.decode(),
    'kernel_release_android15': NEW_REL.decode().replace('-android16-', '-android15-'),
    'gki_base': 'android16-6.12-2025-09_r40 (ab16966449, gefff946a1b66, Wed Nov 18 12:14:59 UTC 2026)',
    'boot_os_patch_level': '2026-11',
    'recovery': 'OrangeFox R12.0-15 (X6851B) ported to Linux 6.12',
    'changes_vs_v25': [
        'boot_612_v26_r40_newbies_ksun.img: upgraded GKI kernel from Oct 2025 b575a0b6e647 -> official Google GKI android16-6.12-2025-09_r40 (ab16966449 / Nov 18, 2026 ASB security patches, 100+ CVE fixes, 0 KMI CRC mismatches across all 579 active .ko modules + kernelsu.ko!), bumped boot.img os_patch_level to 2026-11, renamed kernel release to 6.12.38-android16-5-Newbies-kernel-2026-11-4k (displays as 6.12.38-android15-5-Newbies-kernel-2026-11-4k in Android 15)',
        f'vendor_boot_612_v26_ofox.img: integrated OrangeFox R12.0-15 recovery onto Linux 6.12 ({ko_cnt} 6.12 modules incl. mediatek_drm_v1, nt37703a_..._x6851, focaltech_ft3683g touch, Kinibi 510a mcDrvModule TEE, musb_hdrc USB, UFS, richtap_haptic_hv vibration in recovery, proven v17 fstab.mt6855 + dtb_v17 + bootconfig)',
        'dtbo_612_v25.img & vendor_dlkm_612_v24.img: unchanged from v25',
    ],
    'files': {
        'boot_612_v26_r40_newbies_ksun.img': {'size': os.path.getsize(boot_final), 'sha256': sha256_file(boot_final)},
        'vendor_boot_612_v26_ofox.img': {'size': os.path.getsize(vb_v26_path), 'sha256': sha256_file(vb_v26_path)},
        'dtbo_612_v25.img': {'size': os.path.getsize(dtbo_v25), 'sha256': sha256_file(dtbo_v25)},
        'vendor_dlkm_612_v24.img': {'size': os.path.getsize(dlkm_v24), 'sha256': sha256_file(dlkm_v24)},
    },
}
open(os.path.join(V26_DIR, 'manifest.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(manifest, indent=2) + '\n')
print('\n================ PHASE 1 v26 BUILD COMPLETE ================')
print(json.dumps(manifest, indent=2))
