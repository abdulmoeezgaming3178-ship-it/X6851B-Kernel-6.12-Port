#!/usr/bin/env python3
"""Verify an out-of-tree .ko module's 100% binary ABI compatibility with stock A16 Linux 6.12.38-android16-5."""
import os, sys, struct

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
SYMVERS_PATH = os.path.join(BASE, 'phase2', 'Module.symvers.stock612')

def load_symvers(path):
    sv = {}
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 2:
                sv[parts[1]] = int(parts[0], 16)
    return sv

def parse_elf(path):
    data = open(path, 'rb').read()
    assert data[:4] == b'\x7fELF' and data[4] == 2
    e_shoff = struct.unpack_from('<Q', data, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', data, 58)
    shstr_off = struct.unpack_from('<Q', data, e_shoff + e_shstrndx * e_shentsize + 24)[0]
    secs = {}
    sh_list = []
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        sh = struct.unpack_from('<IIQQQQIIQQ', data, off)
        end = data.index(b'\x00', shstr_off + sh[0])
        name = data[shstr_off + sh[0]:end].decode('ascii', 'replace')
        secs[name] = sh
        sh_list.append((name, sh))
    return data, secs, sh_list

def get_imports(data, secs):
    imports = {}
    if '__versions' in secs:
        _, _, _, _, off, sz, _, _, _, _ = secs['__versions']
        for i in range(0, sz, 64):
            crc = struct.unpack_from('<I', data, off + i)[0]
            name = data[off + i + 8:off + i + 64].split(b'\x00', 1)[0].decode('ascii', 'replace')
            if name:
                imports[name] = crc
    if '__version_ext_names' in secs and '__version_ext_crcs' in secs:
        _, _, _, _, noff, nsz, _, _, _, _ = secs['__version_ext_names']
        _, _, _, _, coff, csz, _, _, _, _ = secs['__version_ext_crcs']
        names = [n.decode('ascii', 'replace') for n in data[noff:noff + nsz].split(b'\x00') if n]
        crcs = struct.unpack_from(f'<{csz // 4}I', data, coff)
        for n, c in zip(names, crcs):
            imports[n] = c
    return imports

def get_exports(data, secs, sh_list):
    exports = {}
    if '__ksymtab' not in secs or '__kcrctab' not in secs or '.symtab' not in secs:
        return exports
    # Read __crc_<sym> from symtab (SHN_ABS) OR __kcrctab aligned with __ksymtab_strings
    _, _, _, _, soff, ssz, slink, _, _, sentsz = secs['.symtab']
    str_off = sh_list[slink][1][4]
    crc_from_sym = {}
    for i in range(ssz // sentsz):
        st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', data, soff + i * sentsz)
        if st_name == 0:
            continue
        end = data.index(b'\x00', str_off + st_name)
        name = data[str_off + st_name:end].decode('ascii', 'replace')
        if name.startswith('__crc_'):
            if st_shndx == 0xfff1:
                crc_from_sym[name[6:]] = st_value & 0xffffffff
            elif 0 < st_shndx < len(sh_list):
                sec_off = sh_list[st_shndx][1][4]
                crc_from_sym[name[6:]] = struct.unpack_from('<I', data, sec_off + st_value)[0]
    # Also parse __kcrctab directly if __ksymtab_strings matches order
    if crc_from_sym:
        return crc_from_sym
    if '__ksymtab_strings' in secs:
        _, _, _, _, kroff, krsz, _, _, _, _ = secs['__kcrctab']
        _, _, _, _, ksoff, kssz, _, _, _, _ = secs['__ksymtab_strings']
        names = [n.decode('ascii', 'replace') for n in data[ksoff:ksoff + kssz].split(b'\x00') if n]
        crcs = struct.unpack_from(f'<{krsz // 4}I', data, kroff)
        for n, c in zip(names, crcs):
            exports[n] = c
    return exports

def main():
    ko_path = sys.argv[1]
    sv = load_symvers(SYMVERS_PATH)
    data, secs, sh_list = parse_elf(ko_path)
    print(f"=== ABI VERIFICATION: {ko_path} ({len(data):,} bytes) ===")

    # 1. modinfo
    _, _, _, _, moff, msz, _, _, _, _ = secs['.modinfo']
    modinfo = [s.decode('utf-8', 'replace') for s in data[moff:moff + msz].split(b'\x00') if s]
    for m in modinfo:
        print(f"  modinfo: {m}")

    # 2. this_module size
    tm_sz = secs['.gnu.linkonce.this_module'][5]
    print(f"  this_module size: {tm_sz} (0x{tm_sz:x}) — expected 1600 (0x640): {'OK' if tm_sz == 1600 else 'MISMATCH!'}")

    # 3. Important sections
    for sec in ['.codetag.alloc_tags', '.init.eh_frame', '__versions', '__version_ext_names', '__version_ext_crcs', '__ksymtab', '__kcrctab']:
        print(f"  section {sec:24s}: {'PRESENT (' + str(secs[sec][5]) + ' B)' if sec in secs else 'absent'}")

    # 4. Verify all imported symbols against stock A16 Module.symvers
    imports = get_imports(data, secs)
    missing = []
    mismatch = []
    for sym, crc in sorted(imports.items()):
        if sym not in sv:
            missing.append((sym, crc))
        elif sv[sym] != crc:
            mismatch.append((sym, crc, sv[sym]))
    print(f"  Imported symbols: {len(imports)} total | {len(missing)} missing | {len(mismatch)} CRC mismatches")
    for sym, crc in missing:
        print(f"    MISSING:  {sym} (0x{crc:08x})")
    for sym, crc, exp in mismatch:
        print(f"    MISMATCH: {sym} got 0x{crc:08x}, stock expects 0x{exp:08x}")

    # 5. Verify all 14 symbols imported by rpmb-mtk.ko & trusted_mem.ko
    required_exports = [
        'mc_close_device', 'mc_free_wsm', 'mc_malloc_wsm', 'mc_notify',
        'mc_open_device', 'mc_open_session', 'mc_wait_notification',
        'teec_close_session', 'teec_finalize_context', 'teec_initialize_context',
        'teec_invoke_command', 'teec_open_session', 'teec_register_shared_memory',
        'teec_release_shared_memory',
    ]
    exports = get_exports(data, secs, sh_list)
    print(f"  Exported symbols: {len(exports)} total")
    exp_bad = 0
    for sym in required_exports:
        want = sv.get(sym)
        got = exports.get(sym)
        status = 'OK' if (got is not None and got == want) else ('MISSING' if got is None else f'CRC MISMATCH got=0x{got:08x} want=0x{want:08x}')
        if status != 'OK':
            exp_bad += 1
        print(f"    export {sym:30s}: got={('0x%08x' % got) if got is not None else 'NONE':10s} want=0x{want:08x} -> {status}")

    ok = (tm_sz == 1600) and not missing and not mismatch and (exp_bad == 0)
    print(f"\nOVERALL ABI VERDICT: {'PASS (100% BINARY COMPATIBLE)' if ok else 'NEEDS ATTENTION'}")
    sys.exit(0 if ok else 1)

if __name__ == '__main__':
    main()
