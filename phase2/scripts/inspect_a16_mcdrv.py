import os, struct, re

base = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port"
# Find stock A16 mcDrvModule.ko
a16_mc = None
for r, ds, fs in os.walk(os.path.join(base, "stock_a16")):
    for f in fs:
        if f == "mcDrvModule.ko":
            a16_mc = os.path.join(r, f)
            break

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
    print(f"Has appended module sig: {data.endswith(b'~Module signature appended~\\n')}")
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
    return exports

a16_exports = set(inspect_ko(a16_mc)) if a16_mc else set()

# Check all stock A16 modules.dep for mcDrvModule
for r, ds, fs in os.walk(os.path.join(base, "stock_a16")):
    for f in fs:
        if f == "modules.dep":
            p = os.path.join(r, f)
            for line in open(p, errors='replace'):
                if 'mcDrvModule' in line:
                    print(f"[modules.dep {p}]: {line.strip()}")

# Check which stock A16 .ko files import any symbol exported by mcDrvModule
print("\n=== Checking all A16 .ko files that import mcDrvModule symbols ===")
for r, ds, fs in os.walk(os.path.join(base, "stock_a16")):
    for f in fs:
        if not f.endswith('.ko') or f == 'mcDrvModule.ko':
            continue
        p = os.path.join(r, f)
        data = open(p, 'rb').read()
        if b'mcDrvModule' in data or any(sym.encode() in data for sym in a16_exports):
            # check modinfo depends and undefined syms
            e_shoff = struct.unpack_from('<Q', data, 40)[0]
            e_shentsize = struct.unpack_from('<H', data, 58)[0]
            e_shnum = struct.unpack_from('<H', data, 60)[0]
            e_shstrndx = struct.unpack_from('<H', data, 62)[0]
            shstr_off = struct.unpack_from('<Q', data, e_shoff + e_shstrndx * e_shentsize + 24)[0]
            used = []
            for i in range(e_shnum):
                off = e_shoff + i * e_shentsize
                sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link, sh_info, sh_addralign, sh_entsize = struct.unpack_from('<IIQQQQIIQQ', data, off)
                end = data.index(b'\x00', shstr_off + sh_name)
                name = data[shstr_off + sh_name:end].decode('ascii', 'replace')
                if name == '.symtab':
                    str_off = struct.unpack_from('<Q', data, e_shoff + sh_link * e_shentsize + 24)[0]
                    for j in range(sh_size // sh_entsize):
                        st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', data, sh_offset + j * sh_entsize)
                        if st_name == 0 or st_shndx != 0: continue
                        end2 = data.index(b'\x00', str_off + st_name)
                        sname = data[str_off + st_name:end2].decode('ascii', 'replace')
                        if sname in a16_exports:
                            used.append(sname)
            if used:
                print(f"  {f}: imports {sorted(used)}")
