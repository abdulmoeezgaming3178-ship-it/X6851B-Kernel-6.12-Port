#!/usr/bin/env python3
"""
Extract exact 6.12.38-android16-5 KMI symbol CRCs (5-column Linux 6.12 Module.symvers) from:
  All stock A16 .ko modules (__version_ext_names/__version_ext_crcs, __versions, and exported __crc_*)
"""
import pathlib, struct

base = pathlib.Path(r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port')
out_dir = base / 'phase2'
out_dir.mkdir(parents=True, exist_ok=True)

sym_crcs = {}
sym_owner = {}
sym_ns = {}
vermagics = set()

roots = [
    ('vendor_boot', base / 'stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules'),
    ('vendor_dlkm', base / 'stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules'),
    ('odm_dlkm',    base / 'stock_a16/unpacked/odm_dlkm/odm_dlkm/lib/modules'),
    ('system_dlkm', base / 'stock_a16/unpacked/system_dlkm/system_dlkm/lib/modules'),
]

ko_count = 0
for tag, root in roots:
    if not root.exists():
        continue
    for ko in sorted(root.glob('*.ko')):
        d = ko.read_bytes()
        if d[:4] != b'\x7fELF':
            continue
        ko_count += 1
        shoff = struct.unpack_from('<Q', d, 40)[0]
        shent, shnum, shstrndx = struct.unpack_from('<HHH', d, 58)
        ss = [struct.unpack_from('<IIQQQQIIQQ', d, shoff + i * shent) for i in range(shnum)]
        st = d[ss[shstrndx][4]:ss[shstrndx][4] + ss[shstrndx][5]]
        nmap = {}
        for s in ss:
            nm = st[s[0]:st.find(b'\x00', s[0])].decode('utf-8', 'replace')
            nmap[nm] = s

        if '.modinfo' in nmap:
            sm = nmap['.modinfo']
            for item in d[sm[4]:sm[4] + sm[5]].split(b'\x00'):
                if item.startswith(b'vermagic='):
                    vermagics.add(item.decode('utf-8', 'replace'))

        # Imported CRCs (Linux 6.12 CONFIG_EXTENDED_MODVERSIONS)
        if '__version_ext_names' in nmap and '__version_ext_crcs' in nmap:
            sn, sc = nmap['__version_ext_names'], nmap['__version_ext_crcs']
            nms = [x.decode('utf-8', 'replace') for x in d[sn[4]:sn[4] + sn[5]].split(b'\x00') if x]
            crs = struct.unpack(f'<{sc[5] // 4}I', d[sc[4]:sc[4] + sc[5]])
            for n, c in zip(nms, crs):
                sym_crcs[n] = c
                sym_owner.setdefault(n, 'vmlinux')
        if '__versions' in nmap:
            sv = nmap['__versions']
            for o in range(0, sv[5], 64):
                c = struct.unpack_from('<Q', d, sv[4] + o)[0]
                n = d[sv[4] + o + 8:sv[4] + o + 64].split(b'\x00')[0].decode('utf-8', 'replace')
                if n:
                    sym_crcs[n] = c & 0xffffffff
                    sym_owner.setdefault(n, 'vmlinux')

        # Exported CRCs & namespaces from module symtab
        if '.symtab' in nmap and '.strtab' in nmap:
            symt = nmap['.symtab']
            strt = d[nmap['.strtab'][4]:nmap['.strtab'][4] + nmap['.strtab'][5]]
            for o in range(0, symt[5], symt[9]):
                st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', d, symt[4] + o)
                nm = strt[st_name:strt.find(b'\x00', st_name)].decode('utf-8', 'replace')
                if nm.startswith('__crc_'):
                    exp_sym = nm[6:]
                    if st_shndx == 0xfff1:  # SHN_ABS
                        crc_val = st_value & 0xffffffff
                    elif 0 < st_shndx < len(ss):
                        sec_off = ss[st_shndx][4]
                        crc_val = struct.unpack_from('<I', d, sec_off + st_value)[0]
                    else:
                        continue
                    # Don't overwrite a real non-zero CRC with 0
                    if crc_val != 0 or exp_sym not in sym_crcs:
                        sym_crcs[exp_sym] = crc_val
                    sym_owner[exp_sym] = ko.stem
                elif nm.startswith('__kstrtabns_'):
                    exp_sym = nm[len('__kstrtabns_'):]
                    if 0 < st_shndx < len(ss):
                        sec_off = ss[st_shndx][4]
                        ns_b = d[sec_off + st_value:d.find(b'\x00', sec_off + st_value)]
                        ns = ns_b.decode('utf-8', 'replace')
                        if ns:
                            sym_ns[exp_sym] = ns

# Known built-in kernel namespaces (vmlinux exports that require MODULE_IMPORT_NS)
for sym in list(sym_crcs.keys()):
    if sym.startswith('dma_buf_'):
        sym_ns.setdefault(sym, 'DMA_BUF')

print(f'Scanned {ko_count} .ko modules | Total unique exact symbol CRCs: {len(sym_crcs)}')

out_file = out_dir / 'Module.symvers.stock612'
with open(out_file, 'w', encoding='utf-8', newline='\n') as f:
    for sym in sorted(sym_crcs.keys()):
        crc = sym_crcs[sym]
        owner = sym_owner.get(sym, 'vmlinux')
        ns = sym_ns.get(sym, '')
        f.write(f'0x{crc:08x}\t{sym}\t{owner}\tEXPORT_SYMBOL\t{ns}\n')
print(f'Wrote {out_file} ({out_file.stat().st_size:,} B)')

for k in ['module_layout', '_printk', '__kmalloc_noprof', 'dma_buf_attach', 'mc_open_device', 'teec_open_session', 'AF_PowerDown']:
    v = sym_crcs.get(k)
    print(f'  {k:28s}: {f"0x{v:08x}" if v is not None else "MISSING"} ({sym_owner.get(k, "-")}) ns={sym_ns.get(k, "")!r}')
