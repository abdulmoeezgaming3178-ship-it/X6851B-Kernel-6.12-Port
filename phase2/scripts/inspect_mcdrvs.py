import os, struct, re

def inspect_ko(path):
    print(f"=== {path} ===")
    data = open(path, 'rb').read()
    e_shoff = struct.unpack_from('<Q', data, 40)[0]
    e_shentsize = struct.unpack_from('<H', data, 58)[0]
    e_shnum = struct.unpack_from('<H', data, 60)[0]
    e_shstrndx = struct.unpack_from('<H', data, 62)[0]
    shstr_off = struct.unpack_from('<Q', data, e_shoff + e_shstrndx * e_shentsize + 24)[0]
    sections = {}
    for i in range(e_shnum):
        off = e_shoff + i * e_shentsize
        sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link, sh_info, sh_addralign, sh_entsize = struct.unpack_from('<IIQQQQIIQQ', data, off)
        end = data.index(b'\x00', shstr_off + sh_name)
        name = data[shstr_off + sh_name:end].decode('ascii', 'replace')
        sections[name] = (sh_type, sh_offset, sh_size, sh_link, sh_entsize)
    print("Sections:", [k for k in sections if k])
    if '.modinfo' in sections:
        _, off, sz, _, _ = sections['.modinfo']
        items = [s.decode('utf-8', 'replace') for s in data[off:off+sz].split(b'\x00') if s]
        print("modinfo:")
        for it in items:
            print("  ", it)
    if '.gnu.linkonce.this_module' in sections:
        _, off, sz, _, _ = sections['.gnu.linkonce.this_module']
        print(f"this_module size: {sz} (0x{sz:x})")
    # Check module signature at end
    has_sig = data.endswith(b'~Module signature appended~\n')
    print(f"Has appended module sig: {has_sig}")
    # Check undefined and exported symbols
    if '.symtab' in sections:
        _, off, sz, link, entsz = sections['.symtab']
        str_off = struct.unpack_from('<Q', data, e_shoff + link * e_shentsize + 24)[0]
        undef = []
        exports = []
        for i in range(sz // entsz):
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', data, off + i * entsz)
            if st_name == 0: continue
            end = data.index(b'\x00', str_off + st_name)
            name = data[str_off + st_name:end].decode('ascii', 'replace')
            bind = st_info >> 4
            if st_shndx == 0 and bind in (1, 2):
                undef.append(name)
            if name.startswith('__ksymtab_'):
                exports.append(name[len('__ksymtab_'):])
        print(f"Undefined symbols ({len(undef)}):", sorted(undef))
        print(f"Exported symbols ({len(exports)}):", sorted(exports))
    # Search for build tag or Kinibi strings
    for pat in [b't-base', b'Kinibi', b'Trustonic', b'mcDrv']:
        ms = re.findall(rb'[\x20-\x7e]{4,}' + pat + rb'[\x20-\x7e]{0,80}', data)
        for m in ms[:5]:
            print("  STR:", m.decode('ascii', 'replace'))

base = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port"
for root_label, rel in [
    ("A16", r"stock_a16\vendor_boot_unpacked"),
    ("A16_vdlkm", r"stock_a16\vendor_dlkm_unpacked"),
    ("A15", r"stock_a15"),
    ("A15_bk", r"backups\live_a15_slot_a"),
]:
    p = os.path.join(base, rel)
    if os.path.exists(p):
        for r, ds, fs in os.walk(p):
            for f in fs:
                if f == "mcDrvModule.ko":
                    inspect_ko(os.path.join(r, f))
