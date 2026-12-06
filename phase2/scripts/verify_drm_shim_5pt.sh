#!/bin/bash
set -e
A15="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
A16="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko"
DRM="/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2"

echo "=== 1. Check CONFIG_KPROBES & vm_mmap in gki612 ==="
grep -E "CONFIG_KPROBES=|CONFIG_KALLSYMS=" /root/gki612/.config
grep -n -C 5 "unsigned long vm_mmap(" /root/gki612/mm/util.c

echo "=== 2. Check drm_ioctl() size handling in gki612/drivers/gpu/drm/drm_ioctl.c ==="
grep -n -A 45 "long drm_ioctl(" /root/gki612/drivers/gpu/drm/drm_ioctl.c

echo "=== 3. Dump A15 mtk_crtc_property and mtk_plane_property EXACT names & min/max/val ==="
python3 - << 'EOF'
import struct
A15 = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko"
data = open(A15, 'rb').read()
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
    if nm in ("mtk_crtc_property", "mtk_plane_property"):
        targets[nm] = (st_shndx, st_val, st_size)
# Check all rela sections targeting .rodata
for nm, (shndx, val, sz) in targets.items():
    sec = secs[shndx]
    print(f"A15 {nm} in {sec['name']}+0x{val:x}, sz={sz} ({sz//40} entries)")
    rsec = byname.get('.rela' + sec['name'])
    relas = {}
    if rsec:
        for off in range(rsec['off'], rsec['off']+rsec['sz'], 24):
            r_off, r_info, r_add = struct.unpack_from('<QQq', data, off)
            snm, ssh, sval, _ = syms[r_info >> 32]
            relas[r_off] = (snm, ssh, r_add)
    for i in range(sz // 40):
        eoff = val + i * 40
        flags, pmin, pmax, pval = struct.unpack_from('<I12xQQQ', data, sec['off'] + eoff)
        r = relas.get(eoff + 8)
        pname = "?"
        if r:
            ssec = secs[r[1]]
            sstart = ssec['off'] + r[2]
            pname = data[sstart:data.find(b'\x00', sstart)].decode('ascii', errors='ignore')
        print(f"  [{i:2d}] {pname:<28} flags=0x{flags:x} min=0x{pmin:x} max=0x{pmax:x} val=0x{pval:x}")
EOF

echo "=== 4. Check struct drm_mtk_get_info in mediatek_drm.h ==="
grep -n -A 35 "struct drm_mtk_get_info" /root/gpu_src/mtk_gpu_hdrs/include/uapi/drm/mediatek_drm.h || grep -n -A 35 "GET_INFO" /root/gpu_src/mtk_gpu_hdrs/include/uapi/drm/mediatek_drm.h

echo "=== 5. Check A16 mtk_drm_bind priv->drm offset ==="
llvm-objdump-19 -dr --disassemble-symbols=mtk_drm_bind "$A16" | head -n 45

echo "=== 6. Check A16 mtk_drm_plane.c usage of state->alpha and state->pixel_blend_mode ==="
grep -rn -C 5 "alpha\|pixel_blend_mode" "$DRM/mtk_drm_plane.c" "$DRM/mtk_disp_ovl.c" | head -n 45
