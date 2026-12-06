#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
echo "A15=$A15"
echo "A16=$A16"

python3 - << EOF
import subprocess, struct

def dump_ioctls(path, label):
    print(f"=== {label}: mtk_ioctls ===")
    # Read ELF sections and relocations for mtk_ioctls
    syms = subprocess.check_output(["llvm-nm-19", "-S", path]).decode()
    for l in syms.splitlines():
        if any(k in l for k in ["mtk_ioctls", "layering_rule", "hrt_calc", "SKIP_CONFIG", "prop_name", "crtc_property", "plane_property"]):
            print("  SYM:", l)
    # Also check strings for SKIP_CONFIG, PLANE_ALPHA, ALPHA_CON
    data = open(path, 'rb').read()
    for s in [b"SKIP_CONFIG", b"PLANE_ALPHA", b"ALPHA_CON", b"PLANE_PROP", b"LAYERING", b"hrt"]:
        idx = data.find(s)
        print(f"  str {s.decode()}: {'FOUND @ '+hex(idx) if idx>=0 else 'MISSING'}")

dump_ioctls("$A15", "A15 (5.10)")
dump_ioctls("$A16", "A16 (6.12)")
EOF

echo "=== Compare mtk_ioctls table entries (cmd, flags, func, name) in A15 vs A16 ==="
python3 - << EOF
import subprocess, struct

def parse_mtk_ioctls(path):
    data = open(path, 'rb').read()
    # Parse ELF64 sections
    e_shoff = struct.unpack_from('<Q', data, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', data, 58)
    shstr_off = struct.unpack_from('<Q', data, e_shoff + e_shstrndx * e_shentsize + 24)[0]
    secs = []
    sec_by_name = {}
    for i in range(e_shnum):
        ent = e_shoff + i * e_shentsize
        sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link, sh_info, sh_align, sh_entsize = struct.unpack_from('<IIQQQQIIQQ', data, ent)
        name = data[shstr_off+sh_name:data.find(b'\x00', shstr_off+sh_name)].decode('ascii', errors='ignore')
        s = dict(idx=i, name=name, type=sh_type, off=sh_offset, sz=sh_size, link=sh_link, info=sh_info, entsize=sh_entsize)
        secs.append(s)
        sec_by_name[name] = s

    # Load symtab
    symtab = sec_by_name['.symtab']
    strtab = secs[symtab['link']]
    syms = []
    target_sym = None
    for off in range(symtab['off'], symtab['off'] + symtab['sz'], 24):
        st_name, st_info, st_other, st_shndx, st_val, st_size = struct.unpack_from('<IBBHQQ', data, off)
        nm = data[strtab['off']+st_name:data.find(b'\x00', strtab['off']+st_name)].decode('ascii', errors='ignore')
        syms.append((nm, st_shndx, st_val, st_size))
        if nm == 'mtk_ioctls':
            target_sym = (nm, st_shndx, st_val, st_size)
    if not target_sym:
        print("mtk_ioctls not found in", path)
        return []
    nm, shndx, val, sz = target_sym
    sec = secs[shndx]
    print(f"{path}: mtk_ioctls in {sec['name']} + 0x{val:x}, size={sz} ({sz//24} entries)")

    # Parse RELA for sec
    rela_name = '.rela' + sec['name']
    relas = {}
    if rela_name in sec_by_name:
        rsec = sec_by_name[rela_name]
        for off in range(rsec['off'], rsec['off'] + rsec['sz'], 24):
            r_off, r_info, r_add = struct.unpack_from('<QQq', data, off)
            sym_i = r_info >> 32
            snm, ssh, sval, _ = syms[sym_i]
            relas[r_off] = (snm, ssh, r_add)

    entries = []
    # struct drm_ioctl_desc { u32 cmd; u32 flags; drm_ioctl_t *func; const char *name; }; = 24 bytes
    for i in range(sz // 24):
        eoff = val + i * 24
        cmd, flags = struct.unpack_from('<II', data, sec['off'] + eoff)
        fn = relas.get(eoff + 8, ('?', 0, 0))
        nm_r = relas.get(eoff + 16, ('?', 0, 0))
        nr = cmd & 0xff
        ioc_sz = (cmd >> 16) & 0x3fff
        ioc_dir = (cmd >> 30) & 3
        entries.append((nr, cmd, ioc_dir, ioc_sz, fn[0]))
    return entries

a15 = parse_mtk_ioctls("$A15")
a16 = parse_mtk_ioctls("$A16")
m15 = {e[0]: e for e in a15}
m16 = {e[0]: e for e in a16}
all_nrs = sorted(set(m15) | set(m16))
print(f"{'NR':>4} | {'A15 cmd/sz/fn':<48} | {'A16 cmd/sz/fn':<48} | DIFF")
for nr in all_nrs:
    e1 = m15.get(nr)
    e2 = m16.get(nr)
    s1 = f"0x{e1[1]:08x} sz={e1[3]:<4} {e1[4]}" if e1 else "MISSING"
    s2 = f"0x{e2[1]:08x} sz={e2[3]:<4} {e2[4]}" if e2 else "MISSING"
    diff = "" if (e1 and e2 and e1[1] == e2[1]) else "<<< DIFF!"
    print(f"0x{nr:02x} | {s1:<48} | {s2:<48} | {diff}")
EOF
