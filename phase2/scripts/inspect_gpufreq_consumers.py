#!/usr/bin/env python3
"""Find every symbol exported by stock A16 mtk_gpufreq_wrapper.ko that other stock A16 .ko modules import."""
import os, struct

base = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
a16_root = os.path.join(base, 'stock_a16')

def get_exports_and_undefs(path):
    d = open(path, 'rb').read()
    if d[:4] != b'\x7fELF':
        return set(), set()
    e_shoff = struct.unpack_from('<Q', d, 40)[0]
    shent, shnum, shstrndx = struct.unpack_from('<HHH', d, 58)
    ss = [struct.unpack_from('<IIQQQQIIQQ', d, e_shoff + i * shent) for i in range(shnum)]
    st = d[ss[shstrndx][4]:ss[shstrndx][4] + ss[shstrndx][5]]
    nmap = {st[s[0]:st.find(b'\x00', s[0])].decode('ascii', 'replace'): s for s in ss}
    exps, undefs = set(), set()
    if '.symtab' in nmap and '.strtab' in nmap:
        symt = nmap['.symtab']
        strt = d[nmap['.strtab'][4]:nmap['.strtab'][4] + nmap['.strtab'][5]]
        for o in range(0, symt[5], symt[9]):
            st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', d, symt[4] + o)
            if not st_name: continue
            nm = strt[st_name:strt.find(b'\x00', st_name)].decode('ascii', 'replace')
            if nm.startswith('__ksymtab_'):
                exps.add(nm[10:])
            elif st_shndx == 0 and (st_info >> 4) in (1, 2):
                undefs.add(nm)
    return exps, undefs

gf_path = os.path.join(a16_root, 'unpacked', 'vendor_dlkm', 'vendor_dlkm', 'lib', 'modules', 'mtk_gpufreq_wrapper.ko')
gf_exps, gf_undefs = get_exports_and_undefs(gf_path)
print(f'mtk_gpufreq_wrapper.ko exports ({len(gf_exps)}):')
used_all = set()
for r, ds, fs in os.walk(a16_root):
    for f in fs:
        if not f.endswith('.ko') or f == 'mtk_gpufreq_wrapper.ko':
            continue
        _, und = get_exports_and_undefs(os.path.join(r, f))
        hit = sorted(und & gf_exps)
        if hit:
            print(f'  {f:35s} imports ({len(hit)}): {hit}')
            used_all.update(hit)
print(f'\nTotal distinct wrapper exports actually imported by other A16 modules: {len(used_all)}')
for s in sorted(used_all):
    print(' ', s)
