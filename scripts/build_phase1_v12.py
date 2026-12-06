#!/usr/bin/env python3
"""
Phase 1 v12 Builder — Fixes A12 gralloc GED_BRIDGE_COMMAND_GE_ALLOC (BridgeID 100) in stock A16 ged.ko!

In v11, PowerVR B-Series BXM-8-256 initialized OpenGL ES 3.2 build 1.15@6133110 cleanly inside
SurfaceFlinger, and allocator@4.0-service-mediatek ran cleanly without crashing!
However, every GraphicBuffer allocation failed with:
    GED: Failed to execute ioctl 3223873380, BridgeID(100), err(-1)
    GraphicBufferAllocator: Failed to allocate (1080 x 2436) ...
    RenderEngine: output buffer not gpu writeable

Root cause (verified by disassembling stock A15 vs A16 ged.ko):
  - All 23 GED bridge ioctls have identical struct sizes between A15 and A16 EXCEPT BridgeID 100
    (GED_BRIDGE_COMMAND_GE_ALLOC):
    * A12 vendor gralloc.rogue.so / libged.so uses GE_ALLOC_STRUCT_NUM = 18 (0x12) -> in_size = 76 (0x4c)
    * Stock A16 ged.ko bumped GE_ALLOC_STRUCT_NUM to 22 (0x16) -> rejects in_size <= 91 (0x5b) with -EFAULT!

Surgical 6-instruction patch to stock A16 ged.ko `.text` (100% preserving all A16 exports/CRCs/KCFI):
  1. ged_dispatch + 0x40 (0x12b8): cmp w19, #0x5b (71016e7f) -> cmp w19, #0x4b (71012e7f)
  2. ged_dispatch + 0x48 (0x12c0): mov w19, #0x5c (52800b93) -> mov w19, #0x4c (52800993)
  3. ged_dispatch + 0x108(0x1380): mov w2,  #0x16 (528002c2) -> mov w2,  #0x12 (52800242)
  4. ged_ge_alloc + 0x74 (0x277f8): mov w8, #0x16 (528002c8) -> mov w8,  #0x12 (52800248)
  5. ged_ge_alloc + 0x9c (0x27820): add x9, x0, #0x58 (91016009) -> add x9, x0, #0x48 (91012009)
  6. ged_ge_alloc + 0xc8 (0x2784c): cmp x8, #0x58 (f101611f) -> cmp x8,  #0x48 (f101211f)
  (kzalloc stays 264 bytes in kmalloc-512, safely larger than 18*12 = 216 bytes.)
"""
import os, struct, shutil, subprocess, hashlib, json, datetime

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
TOOLS = r'C:\Users\amv31\Downloads\MIO-KITCHEN-PREVIEW-5.0.2-WIN\bin\Windows\AMD64'
MKFS_EROFS = os.path.join(TOOLS, 'mkfs.erofs.exe')
EXTRACT_EROFS = os.path.join(TOOLS, 'extract.erofs.exe')

V11_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v11')
V12_DIR = os.path.join(BASE, 'builds', 'phase1_stock612_v12')
WORK = os.path.join(V12_DIR, '_work')
os.makedirs(WORK, exist_ok=True)

STOCK_GED = os.path.join(BASE, 'stock_a16', 'unpacked', 'vendor_dlkm', 'vendor_dlkm', 'lib', 'modules', 'ged.ko')
PATCHED_GED = os.path.join(BASE, 'phase2', 'out', 'ged_a12ge18.ko')


def run_checked(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f'Command failed ({p.returncode}): {cmd}\nSTDOUT:\n{p.stdout}\nSTDERR:\n{p.stderr}')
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


def find_text_section_offset(elf_bytes):
    # ELF64 little-endian header
    assert elf_bytes[:4] == b'\x7fELF' and elf_bytes[4] == 2 and elf_bytes[5] == 1
    e_shoff = struct.unpack_from('<Q', elf_bytes, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', elf_bytes, 58)
    shstr_off = struct.unpack_from('<Q', elf_bytes, e_shoff + e_shstrndx * e_shentsize + 24)[0]
    for i in range(e_shnum):
        ent = e_shoff + i * e_shentsize
        sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size = struct.unpack_from('<IIQQQQ', elf_bytes, ent)
        end = elf_bytes.find(b'\x00', shstr_off + sh_name)
        name = elf_bytes[shstr_off + sh_name:end].decode('ascii', errors='ignore')
        if name == '.text':
            return sh_offset, sh_size
    raise RuntimeError('.text section not found in ELF')


print('=== 1. PATCHING stock A16 ged.ko FOR GE_ALLOC_STRUCT_NUM = 18 ===')
data = bytearray(open(STOCK_GED, 'rb').read())
text_off, text_sz = find_text_section_offset(data)
print(f'ged.ko .text offset=0x{text_off:x}, size=0x{text_sz:x}')

PATCHES = [
    (0x12b8,  0x71016e7f, 0x71012e7f, 'ged_dispatch: cmp w19, #0x5b -> #0x4b'),
    (0x12c0,  0x52800b93, 0x52800993, 'ged_dispatch: mov w19, #0x5c -> #0x4c'),
    (0x1380,  0x528002c2, 0x52800242, 'ged_dispatch: mov w2, #0x16 -> #0x12'),
    (0x277f8, 0x528002c8, 0x52800248, 'ged_ge_alloc: mov w8, #0x16 -> #0x12'),
    (0x27820, 0x91016009, 0x91012009, 'ged_ge_alloc: add x9, x0, #0x58 -> #0x48'),
    (0x2784c, 0xf101611f, 0xf101211f, 'ged_ge_alloc: cmp x8, #0x58 -> #0x48'),
]

for voff, old_insn, new_insn, desc in PATCHES:
    foff = text_off + voff
    cur = struct.unpack_from('<I', data, foff)[0]
    assert cur == old_insn, f'Mismatch at 0x{voff:x} (file 0x{foff:x}): got 0x{cur:08x}, expected 0x{old_insn:08x}'
    struct.pack_into('<I', data, foff, new_insn)
    print(f'  PATCHED 0x{voff:05x} (file 0x{foff:05x}): 0x{old_insn:08x} -> 0x{new_insn:08x} ({desc})')

open(PATCHED_GED, 'wb').write(data)
print(f'Wrote {PATCHED_GED} ({len(data):,} B, sha256={sha256_file(PATCHED_GED)})')

print('\n=== 2. STAGING & PACKING vendor_dlkm_612_v12.img ===')
dlkm_stage = os.path.join(WORK, 'vendor_dlkm_stage')
if os.path.exists(dlkm_stage):
    shutil.rmtree(dlkm_stage)
shutil.copytree(os.path.join(V11_DIR, '_work', 'vendor_dlkm_stage'), dlkm_stage)
shutil.copy2(PATCHED_GED, os.path.join(dlkm_stage, 'lib', 'modules', 'ged.ko'))

fs_cfg_path = os.path.join(WORK, 'vendor_dlkm_fs_config')
fc_path = os.path.join(WORK, 'vendor_dlkm_file_contexts')
shutil.copy2(os.path.join(V11_DIR, '_work', 'vendor_dlkm_fs_config'), fs_cfg_path)
shutil.copy2(os.path.join(V11_DIR, '_work', 'vendor_dlkm_file_contexts'), fc_path)

dlkm_out = os.path.join(V12_DIR, 'vendor_dlkm_612_v12.img')
if os.path.exists(dlkm_out):
    os.remove(dlkm_out)
out = run_checked([
    MKFS_EROFS, '-zlz4hc,9', '-T', '1230768000',
    '--mount-point=/vendor_dlkm',
    f'--fs-config-file={fs_cfg_path}',
    f'--file-contexts={fc_path}',
    dlkm_out, dlkm_stage,
])
print(out.strip())
dlkm_sz = os.path.getsize(dlkm_out)
assert dlkm_sz <= 26669056, f'vendor_dlkm_612_v12.img ({dlkm_sz}) exceeds 26,669,056!'
sb = open(dlkm_out, 'rb').read(2048)[1024:1152]
e_magic, _, _, e_blksz = struct.unpack_from('<IIIB', sb, 0)
assert e_magic == 0xE0F5E1E2 and (1 << e_blksz) == 4096
run_checked([EXTRACT_EROFS, '-i', dlkm_out, '-p'])

manifest = {
    'build': 'phase1_stock612_v12',
    'created_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'changes_vs_v11': [
        'ged.ko: 6-instruction binary patch changing GE_ALLOC_STRUCT_NUM from 22 (A16) to 18 (A12) in ged_dispatch and ged_ge_alloc so A12 gralloc.rogue.so / allocator@4.0 BridgeID(100) GE_ALLOC (76 B) succeeds',
    ],
    'files': {
        'ged_a12ge18.ko': {'size': len(data), 'sha256': sha256_file(PATCHED_GED)},
        'vendor_dlkm_612_v12.img': {'size': dlkm_sz, 'sha256': sha256_file(dlkm_out)},
    },
}
open(os.path.join(V12_DIR, 'manifest.json'), 'w').write(json.dumps(manifest, indent=2))
print(json.dumps(manifest, indent=2))
