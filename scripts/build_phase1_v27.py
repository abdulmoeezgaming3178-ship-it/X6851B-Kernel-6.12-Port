#!/usr/bin/env python3
"""
Phase 1 v27 Builder — DSU / Unsigned GSI & Custom ROM AVB-Free First-Stage fstab Fix
for Infinix X6851B (Linux 6.12.38 + OrangeFox R12.0-15 + Fenrir LK compatibility)

Produces 1 updated image (boot v26, dtbo v25, vendor_dlkm v24 are unchanged!):
  - vendor_boot_612_v27_ofox.img
      - Identical to vendor_boot_612_v26_ofox.img (OrangeFox R12.0-15 on Linux 6.12,
        all 6.12 kernel modules including touch/haptics/TEE/DRM, proven dtb_v17 +
        bootconfig + spec-compliant v4 header), EXCEPT:
      - Updates `first_stage_ramdisk/fstab.mt6855` to fix DSU (`gsid`) booting with
        Fenrir LK (`device_state=locked`, `veritymode=enforcing`, `verifiedbootstate=green`)
        while keeping `vbmeta_a` untouched (`flags=0x00000000`) and requiring ZERO `/data` wipe:
          1. Strips `avb=vbmeta_system`, `avb`, and `avb_keys=...` from all first-stage
             dynamic partitions (`system`, `system_ext`, `vendor`, `product`, `vendor_dlkm`,
             `odm_dlkm`, and all `tr_*`), and comments out `vbmeta_system` (`avb=vbmeta`) —
             matching the user's working 5.10 OrangeFox `first_stage_ramdisk/fstab.mt6855`
             so `first_stage_init` never falls back to stock XOS 15's dm-verity hashtree
             on unsigned DSU/GSI/OEM-port images (`dm-verity device corrupted`).
          2. Provides BOTH `erofs` AND `ext4` mount lines for `system`, `system_ext`,
             `vendor`, `product`, `vendor_dlkm`, `odm_dlkm`, and `tr_*` (plus `tr_overlayfs`
             with `nofail`) so both EROFS and EXT4 DSUs / custom ROMs / OEM ports mount.
          3. Preserves X6851B Linux 6.12's `sysfs_path=/sys/devices/platform/soc/112b0000.ufshci`
             on `userdata` and removes `formattable` from `/mnt/vendor/persist` for safety.
"""
import datetime
import hashlib
import json
import os
import shutil
import struct
import subprocess

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MAGISKBOOT = os.path.join(TOOLS, 'magiskboot.exe')

V24_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v24')
V25_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v25')
V26_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v26')
V27_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v27')
WORK = os.path.join(V27_DIR, '_work')

V26_VB = os.path.join(V26_DIR, 'vendor_boot_612_v26_ofox.img')
V27_VB = os.path.join(V27_DIR, 'vendor_boot_612_v27_ofox.img')

FSTAB_V27 = """\
# 1 "vendor/mediatek/proprietary/hardware/fstab/mt6855/fstab.in.mt6855"
# 1 "<built-in>" 1
# 1 "<built-in>" 3
# 341 "<built-in>" 3
# 1 "<command line>" 1
# 1 "<built-in>" 2
# 1 "vendor/mediatek/proprietary/hardware/fstab/mt6855/fstab.in.mt6855" 2
# 176 "vendor/mediatek/proprietary/hardware/fstab/mt6855/fstab.in.mt6855"
system /system erofs ro wait,slotselect,logical,first_stage_mount
system /system ext4 ro wait,slotselect,logical,first_stage_mount

system_ext /system_ext erofs ro wait,slotselect,logical,first_stage_mount
system_ext /system_ext ext4 ro wait,slotselect,logical,first_stage_mount

vendor /vendor erofs ro wait,slotselect,logical,first_stage_mount
vendor /vendor ext4 ro wait,slotselect,logical,first_stage_mount

product /product erofs ro wait,slotselect,logical,first_stage_mount
product /product ext4 ro wait,slotselect,logical,first_stage_mount

vendor_dlkm /vendor_dlkm erofs ro wait,slotselect,logical,first_stage_mount
vendor_dlkm /vendor_dlkm ext4 ro wait,slotselect,logical,first_stage_mount

odm_dlkm /odm_dlkm ext4 ro wait,slotselect,logical,first_stage_mount
odm_dlkm /odm_dlkm erofs ro wait,slotselect,logical,first_stage_mount

/dev/block/by-name/metadata /metadata ext4 noatime,nosuid,nodev,discard wait,check,formattable,first_stage_mount

/dev/block/by-name/userdata /data f2fs noatime,nosuid,nodev,discard,noflush_merge,fsync_mode=nobarrier,reserve_root=134217,resgid=1065,inlinecrypt wait,check,formattable,quota,latemount,resize,reservedsize=128m,checkpoint=fs,fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized,keydirectory=/metadata/vold/metadata_encryption,fsverity,sysfs_path=/sys/devices/platform/soc/112b0000.ufshci

/dev/block/by-name/tranfs /tranfs ext4 noatime,nosuid,nodev,noauto_da_alloc,discard wait,check,formattable,nofail,first_stage_mount

/dev/block/by-name/protect1 /mnt/vendor/protect_f ext4 noatime,nosuid,nodev,noauto_da_alloc,commit=1,nodelalloc wait,check,formattable
/dev/block/by-name/protect2 /mnt/vendor/protect_s ext4 noatime,nosuid,nodev,noauto_da_alloc,commit=1,nodelalloc wait,check,formattable
/dev/block/by-name/nvdata /mnt/vendor/nvdata ext4 noatime,nosuid,nodev,noauto_da_alloc,commit=1,nodelalloc wait,check,formattable
/dev/block/by-name/nvcfg /mnt/vendor/nvcfg ext4 noatime,nosuid,nodev,noauto_da_alloc,commit=1,nodelalloc wait,check,formattable

/dev/block/by-name/persist /mnt/vendor/persist ext4 noatime,nosuid,nodev,noauto_da_alloc,commit=1,nodelalloc wait,check

/devices/platform/soc/11240000.mmc* auto auto defaults voldmanaged=sdcard1:auto,encryptable=userdata
/devices/platform/soc/soc:odm/11230000.msdc* auto auto defaults voldmanaged=sdcard1:auto,encryptable=userdata

/devices/platform/soc/mt_usb* auto vfat defaults voldmanaged=usbotg:auto,encryptable=userdata

/dev/block/by-name/frp /persistent emmc defaults defaults

/dev/block/by-name/nvram /nvram emmc defaults defaults
/dev/block/by-name/proinfo /proinfo emmc defaults defaults
/dev/block/by-name/lk1 /lk1 emmc defaults defaults
/dev/block/by-name/bootloader2 /bootloader2 emmc defaults defaults
/dev/block/by-name/para /para emmc defaults defaults
/dev/block/by-name/misc /misc emmc defaults defaults

/dev/block/by-name/boot /boot emmc defaults first_stage_mount,nofail,slotselect

/dev/block/by-name/vbmeta_vendor /vbmeta_vendor emmc defaults first_stage_mount,nofail,slotselect
# /dev/block/by-name/vbmeta_system /vbmeta_system emmc defaults first_stage_mount,nofail,slotselect,avb=vbmeta

/dev/block/by-name/logo /logo emmc defaults defaults
/dev/block/by-name/expdb /expdb emmc defaults defaults
/dev/block/by-name/seccfg /seccfg emmc defaults defaults

/dev/block/by-name/tee1 /tee1 emmc defaults defaults
/dev/block/by-name/tee2 /tee2 emmc defaults defaults

/dev/block/by-name/scp1 /scp1 emmc defaults defaults
/dev/block/by-name/scp2 /scp2 emmc defaults defaults

/dev/block/by-name/sspm1 /sspm1 emmc defaults defaults
/dev/block/by-name/sspm2 /sspm2 emmc defaults defaults

/dev/block/by-name/dpm1 /dpm1 emmc defaults defaults
/dev/block/by-name/dpm2 /dpm2 emmc defaults defaults

/dev/block/by-name/mcupm1 /mcupm1 emmc defaults defaults
/dev/block/by-name/mcupm2 /mcupm2 emmc defaults defaults

/dev/block/by-name/md1img /md1img emmc defaults defaults
/dev/block/by-name/md1dsp /md1dsp emmc defaults defaults
/dev/block/by-name/md1arm7 /md1arm7 emmc defaults defaults
/dev/block/by-name/md3img /md3img emmc defaults defaults

/dev/block/by-name/gz1 /gz1 emmc defaults defaults
/dev/block/by-name/gz2 /gz2 emmc defaults defaults
/dev/block/by-name/ccu /ccu emmc defaults defaults
/dev/block/by-name/vcp /vcp emmc defaults defaults
/dev/block/by-name/gpueb /gpueb emmc defaults defaults
/dev/block/by-name/mcf_ota /mcf_ota emmc defaults defaults
/dev/block/by-name/vendor_boot /vendor_boot emmc defaults defaults
/dev/block/by-name/mvpu_algo1 /mvpu_algo1 emmc defaults defaults
/dev/block/by-name/mvpu_algo2 /mvpu_algo2 emmc defaults defaults
/dev/block/by-name/apusys1 /apusys1 emmc defaults defaults
/dev/block/by-name/apusys2 /apusys2 emmc defaults defaults

/dev/block/by-name/spmfw /spmfw emmc defaults defaults

/dev/block/by-name/pi_img /pi_img emmc defaults defaults
/dev/block/by-name/boot_para /boot_para emmc defaults defaults
/dev/block/by-name/odmdtbo /odmdtbo emmc defaults defaults
/dev/block/by-name/dtbo /dtbo emmc defaults defaults

/dev/block/by-name/otp /otp emmc defaults defaults

/dev/block/by-name/vbmeta /vbmeta emmc defaults defaults

/dev/block/by-name/tkv /tkv emmc defaults defaults

tr_mi /tr_mi erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_mi /tr_mi ext4 ro wait,slotselect,logical,first_stage_mount,nofail
tr_theme /tr_theme erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_theme /tr_theme ext4 ro wait,slotselect,logical,first_stage_mount,nofail
tr_region /tr_region erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_region /tr_region ext4 ro wait,slotselect,logical,first_stage_mount,nofail
tr_company /tr_company erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_company /tr_company ext4 ro wait,slotselect,logical,first_stage_mount,nofail
tr_carrier /tr_carrier erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_carrier /tr_carrier ext4 ro wait,slotselect,logical,first_stage_mount,nofail
tr_product /tr_product erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_product /tr_product ext4 ro wait,slotselect,logical,first_stage_mount,nofail
tr_preload /tr_preload erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_preload /tr_preload ext4 ro wait,slotselect,logical,first_stage_mount,nofail
tr_overlayfs /tr_overlayfs erofs ro wait,slotselect,logical,first_stage_mount,nofail
tr_overlayfs /tr_overlayfs ext4 ro wait,slotselect,logical,first_stage_mount,nofail
"""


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
        magic = data[pos:pos + 6]
        if magic not in (b'070701', b'070702'):
            if data[pos:pos + 1] == b'\x00':
                nxt = data.find(b'070701', pos)
                if nxt == -1:
                    break
                pos = nxt
                continue
            raise ValueError(f'Invalid CPIO magic at {pos}: {magic!r}')
        fields = [int(data[pos + 6 + i * 8:pos + 14 + i * 8], 16) for i in range(13)]
        ino, mode, uid, gid, nlink, mtime, filesize, devmaj, devmin, rdevmaj, rdevmin, namesize, check = fields
        name_start = pos + 110
        name = data[name_start:name_start + namesize - 1].decode('utf-8', errors='surrogateescape')
        data_start = (name_start + namesize + 3) & ~3
        body = data[data_start:data_start + filesize]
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
            '070701'
            f'{ino:08x}{e["mode"]:08x}{e.get("uid", 0):08x}{e.get("gid", 0):08x}'
            f'{e.get("nlink", 1):08x}{e.get("mtime", 0):08x}{len(body):08x}'
            f'{e.get("devmaj", 0):08x}{e.get("devmin", 0):08x}'
            f'{e.get("rdevmaj", 0):08x}{e.get("rdevmin", 0):08x}'
            f'{len(name_bytes):08x}00000000'
        ).encode('ascii')
        out.extend(hdr)
        out.extend(name_bytes)
        while len(out) % 4:
            out.append(0)
        out.extend(body)
        while len(out) % 4:
            out.append(0)
    trailer = b'TRAILER!!!\x00'
    out.extend(f'070701{0:08x}{0:08x}{0:08x}{0:08x}{1:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{0:08x}{len(trailer):08x}00000000'.encode('ascii'))
    out.extend(trailer)
    while len(out) % 4:
        out.append(0)
    return bytes(out)


def main():
    assert os.path.exists(V26_VB), f'Missing {V26_VB}'
    assert os.path.exists(MAGISKBOOT), f'Missing {MAGISKBOOT}'
    if os.path.exists(WORK):
        shutil.rmtree(WORK)
    os.makedirs(WORK, exist_ok=True)

    print(f'=== Building {os.path.basename(V27_VB)} from v26 ===')
    raw = open(V26_VB, 'rb').read()
    hdr = struct.unpack_from('<8sIIIII2048sI16sIIQIIII', raw, 0)
    (
        magic, h_ver, page_size, k_addr, r_addr, vr_sz,
        cmdline, tags_addr, name_16, h_sz,
        dtb_sz, dtb_addr, rtbl_sz, rtbl_num, rtbl_esz, bc_sz
    ) = hdr
    assert magic == b'VNDRBOOT' and h_ver == 4 and rtbl_num == 2 and rtbl_esz == 108

    align = lambda x: ((x + page_size - 1) // page_size) * page_size
    off_ram = align(h_sz)
    off_dtb = off_ram + align(vr_sz)
    off_rtbl = off_dtb + align(dtb_sz)
    off_bc = off_rtbl + align(rtbl_sz)

    ram_blob = raw[off_ram:off_ram + vr_sz]
    dtb_blob = raw[off_dtb:off_dtb + dtb_sz]
    rtbl_blob = raw[off_rtbl:off_rtbl + rtbl_sz]
    bc_blob = raw[off_bc:off_bc + bc_sz]

    e0_sz, e0_off, e0_type = struct.unpack_from('<III', rtbl_blob, 0)
    e1_sz, e1_off, e1_type = struct.unpack_from('<III', rtbl_blob, 108)
    assert e0_type == 1 and e1_type == 2

    e0_lz4 = ram_blob[e0_off:e0_off + e0_sz]
    e1_lz4 = ram_blob[e1_off:e1_off + e1_sz]
    print(f'  v26 fragments: e0(PLATFORM)={len(e0_lz4):,} B, e1(RECOVERY)={len(e1_lz4):,} B, dtb={len(dtb_blob):,} B, bc={len(bc_blob)} B')

    e1_lz4_in = os.path.join(WORK, 'v26_e1.lz4')
    e1_cpio_in = os.path.join(WORK, 'v26_e1.cpio')
    open(e1_lz4_in, 'wb').write(e1_lz4)
    run_checked([MAGISKBOOT, 'decompress', e1_lz4_in, e1_cpio_in], cwd=WORK)
    entries = parse_cpio(open(e1_cpio_in, 'rb').read())

    # Replace ONLY first_stage_ramdisk/fstab.mt6855
    replaced = 0
    new_entries = []
    fstab_bytes = FSTAB_V27.encode('utf-8')
    for e in entries:
        if e['name'] == 'first_stage_ramdisk/fstab.mt6855':
            e = dict(e)
            e['body'] = fstab_bytes
            replaced += 1
        new_entries.append(e)
    assert replaced == 1, f'Expected 1 first_stage_ramdisk/fstab.mt6855 entry, found {replaced}'

    e1_cpio_out = os.path.join(WORK, 'v27_e1.cpio')
    e1_lz4_out = os.path.join(WORK, 'v27_e1.lz4')
    open(e1_cpio_out, 'wb').write(build_cpio(new_entries))
    run_checked([MAGISKBOOT, 'compress=lz4_legacy', e1_cpio_out, e1_lz4_out], cwd=WORK)
    v27_e1_lz4 = open(e1_lz4_out, 'rb').read()

    new_ram_blob = e0_lz4 + v27_e1_lz4
    rt_e0 = struct.pack('<III32s16I', len(e0_lz4), 0, 1, b'', *([0] * 16))
    rt_e1 = struct.pack('<III32s16I', len(v27_e1_lz4), len(e0_lz4), 2, b'recovery', *([0] * 16))
    new_rtbl = rt_e0 + rt_e1
    assert len(new_rtbl) == 216

    new_hdr = struct.pack(
        '<8sIIIII2048sI16sIIQIIII',
        b'VNDRBOOT', 4, page_size, k_addr, r_addr, len(new_ram_blob),
        cmdline, tags_addr, name_16, 2128,
        len(dtb_blob), dtb_addr, len(new_rtbl), 2, 108, len(bc_blob)
    )
    pad_page = lambda b: b + (b'\x00' * (page_size - (len(b) % page_size)) if len(b) % page_size else b'')
    vb_out = pad_page(new_hdr) + pad_page(new_ram_blob) + pad_page(dtb_blob) + pad_page(new_rtbl) + pad_page(bc_blob)
    assert len(vb_out) <= 67108864, f'vendor_boot exceeds 64 MiB: {len(vb_out):,}'

    os.makedirs(V27_DIR, exist_ok=True)
    open(V27_VB, 'wb').write(vb_out)

    # Full round-trip verification
    ver_dir = os.path.join(WORK, 'verify')
    os.makedirs(ver_dir, exist_ok=True)
    uout = run_checked([MAGISKBOOT, 'unpack', V27_VB], cwd=ver_dir)
    print('  VERIFY magiskboot unpack:\n' + '\n'.join('    ' + l for l in uout.strip().splitlines()))

    open(os.path.join(ver_dir, 'e0.lz4'), 'wb').write(new_ram_blob[:len(e0_lz4)])
    open(os.path.join(ver_dir, 'e1.lz4'), 'wb').write(new_ram_blob[len(e0_lz4):])
    run_checked([MAGISKBOOT, 'decompress', 'e0.lz4', 'e0.cpio'], cwd=ver_dir)
    run_checked([MAGISKBOOT, 'decompress', 'e1.lz4', 'e1.cpio'], cwd=ver_dir)
    ve1_map = {e['name']: e for e in parse_cpio(open(os.path.join(ver_dir, 'e1.cpio'), 'rb').read())}
    assert len(ve1_map) == len(entries), f'Entry count changed: {len(ve1_map)} vs {len(entries)}'

    # Verify fstab contents: zero active avb/avb_keys lines, both erofs & ext4 for all dynamic parts, 112b0000.ufshci kept
    ver_fstab = ve1_map['first_stage_ramdisk/fstab.mt6855']['body'].decode('utf-8')
    active_lines = [l.strip() for l in ver_fstab.splitlines() if l.strip() and not l.strip().startswith('#')]
    avb_lines = [l for l in active_lines if 'avb' in l]
    assert not avb_lines, f'Found unexpected active avb lines in fstab: {avb_lines}'
    for part in ('system', 'system_ext', 'vendor', 'product', 'vendor_dlkm', 'odm_dlkm',
                 'tr_mi', 'tr_theme', 'tr_region', 'tr_company', 'tr_carrier', 'tr_product', 'tr_preload', 'tr_overlayfs'):
        erofs_ok = any(l.startswith(f'{part} /{part} erofs ') for l in active_lines)
        ext4_ok = any(l.startswith(f'{part} /{part} ext4 ') for l in active_lines)
        assert erofs_ok and ext4_ok, f'Missing erofs/ext4 line for {part}: erofs={erofs_ok} ext4={ext4_ok}'
    assert any('112b0000.ufshci' in l and '/data' in l for l in active_lines), 'Missing 112b0000.ufshci on /data!'
    assert any('/mnt/vendor/persist' in l and 'formattable' not in l for l in active_lines), 'persist should not be formattable!'
    for must in (
        'system/bin/recovery', 'init.recovery.mt6855.rc', 'init.tee.rc',
        'lib/modules/mediatek_drm_v1.ko', 'lib/modules/nt37703a_fhdp_dsi_vdo_tm_tm_120hz_x6851.ko',
        'lib/modules/focaltech_ft3683g.ko', 'lib/modules/adaptive-ts.ko',
        'lib/modules/mcDrvModule.ko', 'lib/modules/richtap_haptic_hv.ko',
    ):
        assert must in ve1_map, f'Missing {must}!'

    boot_v26 = os.path.join(V26_DIR, 'boot_612_v26_r40_newbies_ksun.img')
    dtbo_v25 = os.path.join(V25_DIR, 'dtbo_612_v25.img')
    dlkm_v24 = os.path.join(V24_DIR, 'vendor_dlkm_612_v24.img')

    manifest = {
        'build': 'phase1_stock612_v27',
        'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'kernel_release_raw': '6.12.38-android16-5-Newbies-kernel-2026-11-4k',
        'kernel_release_android15': '6.12.38-android15-5-Newbies-kernel-2026-11-4k',
        'recovery': 'OrangeFox R12.0-15 (X6851B) ported to Linux 6.12',
        'changes_vs_v26': [
            'vendor_boot_612_v27_ofox.img: stripped avb/avb=vbmeta_system/avb_keys from first_stage_ramdisk/fstab.mt6855 (and commented out vbmeta_system) so unsigned DSU/GSI/OEM-port images boot cleanly alongside Fenrir LK (device_state=locked, veritymode=enforcing) without dm-verity corruption or wiping /data; added erofs+ext4 mount pairs for all dynamic partitions (system, system_ext, vendor, product, vendor_dlkm, odm_dlkm, tr_* + tr_overlayfs) while preserving 112b0000.ufshci on /data and all v26 OrangeFox R12.0-15 + 6.12 modules',
            'boot_612_v26_r40_newbies_ksun.img, dtbo_612_v25.img, vendor_dlkm_612_v24.img: unchanged from v26',
        ],
        'files': {
            'vendor_boot_612_v27_ofox.img': {'size': os.path.getsize(V27_VB), 'sha256': sha256_file(V27_VB)},
            'boot_612_v26_r40_newbies_ksun.img': {'size': os.path.getsize(boot_v26), 'sha256': sha256_file(boot_v26)},
            'dtbo_612_v25.img': {'size': os.path.getsize(dtbo_v25), 'sha256': sha256_file(dtbo_v25)},
            'vendor_dlkm_612_v24.img': {'size': os.path.getsize(dlkm_v24), 'sha256': sha256_file(dlkm_v24)},
        },
    }
    open(os.path.join(V27_DIR, 'manifest.json'), 'w', encoding='utf-8', newline='\n').write(json.dumps(manifest, indent=2) + '\n')
    # Clean _work dir after verification so build folder stays tidy
    shutil.rmtree(WORK)
    print(f'  [OK] {V27_VB} verified ({os.path.getsize(V27_VB):,} B / {os.path.getsize(V27_VB)/1048576:.2f} MiB, sha256={manifest["files"]["vendor_boot_612_v27_ofox.img"]["sha256"]})')


if __name__ == '__main__':
    main()
