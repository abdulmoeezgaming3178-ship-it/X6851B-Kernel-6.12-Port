#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"

echo "=== 1. Check 0x4c..0x66 in mtk_ioctls (A15 vs A16) ==="
python3 - << EOF
import struct
def parse_ioctls(path):
    data = open(path, 'rb').read()
    e_shoff = struct.unpack_from('<Q', data, 40)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from('<HHH', data, 58)
    shstr_off = struct.unpack_from('<Q', data, e_shoff + e_shstrndx * e_shentsize + 24)[0]
    secs, byname = [], {}
    for i in range(e_shnum):
        ent = e_shoff + i * e_shentsize
        sh_name, sh_type, sh_flags, sh_addr, sh_offset, sh_size, sh_link, sh_info, sh_align, sh_entsize = struct.unpack_from('<IIQQQQIIQQ', data, ent)
        name = data[shstr_off+sh_name:data.find(b'\x00', shstr_off+sh_name)].decode('ascii', errors='ignore')
        s = dict(idx=i, name=name, off=sh_offset, sz=sh_size, link=sh_link)
        secs.append(s); byname[name] = s
    symtab = byname['.symtab']; strtab = secs[symtab['link']]
    syms = []; tgt = None
    for off in range(symtab['off'], symtab['off']+symtab['sz'], 24):
        st_name, st_info, st_other, st_shndx, st_val, st_size = struct.unpack_from('<IBBHQQ', data, off)
        nm = data[strtab['off']+st_name:data.find(b'\x00', strtab['off']+st_name)].decode('ascii', errors='ignore')
        syms.append(nm)
        if nm == 'mtk_ioctls': tgt = (st_shndx, st_val, st_size)
    sec = secs[tgt[0]]; rsec = byname.get('.rela'+sec['name'])
    relas = {}
    if rsec:
        for off in range(rsec['off'], rsec['off']+rsec['sz'], 24):
            r_off, r_info, r_add = struct.unpack_from('<QQq', data, off)
            relas[r_off] = syms[r_info >> 32]
    res = {}
    for i in range(tgt[2]//24):
        eoff = tgt[1] + i*24
        cmd, flags = struct.unpack_from('<II', data, sec['off']+eoff)
        res[cmd & 0xff] = (cmd, (cmd>>16)&0x3fff, relas.get(eoff+8, '?'))
    return res

m15 = parse_ioctls("$A15"); m16 = parse_ioctls("$A16")
for nr in range(0x4c, 0x67):
    e1, e2 = m15.get(nr), m16.get(nr)
    if e1 or e2:
        s1 = f"0x{e1[0]:08x} sz={e1[1]:<4} {e1[2]}" if e1 else "MISSING"
        s2 = f"0x{e2[0]:08x} sz={e2[1]:<4} {e2[2]}" if e2 else "MISSING"
        d = "" if (e1 and e2 and e1[0]==e2[0]) else "<<< DIFF"
        print(f"0x{nr:02x} | {s1:<42} | {s2:<42} | {d}")
EOF

echo "=== 2. Check A15 vs A16 mtk_layering_rule_ioctl disassembly ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_layering_rule_ioctl "$A15"
llvm-objdump-19 -dr --disassemble-symbols=mtk_layering_rule_ioctl "$A16"

echo "=== 3. Check if /root/gpu_src has mediatek_drm_v1 or drm headers ==="
find /root -iname "*layering_rule*" -o -iname "*mediatek_drm.h" 2>/dev/null | head -n 20
