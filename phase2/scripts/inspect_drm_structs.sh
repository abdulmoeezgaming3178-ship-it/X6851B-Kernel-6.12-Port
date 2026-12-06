#!/bin/bash
set -e
echo "=== 1. struct drm_mtk_layering_info & drm_mtk_layer_config in /root/gpu_src/mtk_gpu_hdrs/include/uapi/drm/mediatek_drm.h ==="
grep -n -A 90 "struct drm_mtk_layer_config" /root/gpu_src/mtk_gpu_hdrs/include/uapi/drm/mediatek_drm.h | head -n 110

echo "=== 2. Check A15 vs A16 mtk_crtc_property & mtk_plane_property strings ==="
python3 - << 'EOF'
import struct
def dump_props(path, sym_names):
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
    syms = []; targets = {}
    for off in range(symtab['off'], symtab['off']+symtab['sz'], 24):
        st_name, st_info, st_other, st_shndx, st_val, st_size = struct.unpack_from('<IBBHQQ', data, off)
        nm = data[strtab['off']+st_name:data.find(b'\x00', strtab['off']+st_name)].decode('ascii', errors='ignore')
        syms.append((nm, st_shndx, st_val, st_size))
        if nm in sym_names:
            targets[nm] = (st_shndx, st_val, st_size)
    for nm, (shndx, val, sz) in targets.items():
        sec = secs[shndx]
        rsec = byname.get('.rela' + sec['name'])
        relas = {}
        if rsec:
            for off in range(rsec['off'], rsec['off']+rsec['sz'], 24):
                r_off, r_info, r_add = struct.unpack_from('<QQq', data, off)
                snm, ssh, sval, _ = syms[r_info >> 32]
                relas[r_off] = (snm, ssh, r_add)
        print(f"  {nm} ({sec['name']}+0x{val:x}, sz={sz}):")
        # struct mtk_drm_property { int flags; char *name; unsigned long min; unsigned long max; unsigned long val; } = 40 bytes
        for i in range(sz // 40):
            eoff = val + i * 40
            r = relas.get(eoff + 8)
            if r:
                ssec = secs[r[1]]
                sstart = ssec['off'] + r[2]
                s = data[sstart:data.find(b'\x00', sstart)].decode('ascii', errors='ignore')
                print(f"    [{i:2d}] {s}")

print("--- A16 ---")
dump_props("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko",
           {"mtk_crtc_property", "mtk_plane_property"})
EOF
