#!/usr/bin/env bash
set -euo pipefail
echo "=== 1. gki612/drivers/gpu/drm/drm_ioctl.c lines 740-810 ==="
nl -ba /root/gki612/drivers/gpu/drm/drm_ioctl.c | sed -n '740,810p'

echo "=== 2. mtk_layering_rule_base.c lines 5155-5410 (second half of layering_rule_start) ==="
nl -ba /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/mtk_layering_rule_base.c | sed -n '5155,5410p'

echo "=== 3. Check A15 vs A16 mtk_drm_get_info_ioctl (0x4a) & ALL ioctls 0x40..0xa0 ==="
python3 - <<'PY'
import struct, subprocess
from elftools.elf.elffile import ELFFile

def dump_ioctls(path, sym):
    with open(path, 'rb') as f:
        elf = ELFFile(f)
        symtab = elf.get_section_by_name('.symtab')
        s = [x for x in symtab.iter_symbols() if x.name == sym]
        if not s:
            print(f"{sym} not found in {path}")
            return
        s = s[0]
        sec = elf.get_section(s['st_shndx'])
        sec_idx = s['st_shndx']
        val = s['st_value']
        size = s['st_size']
        data = sec.data()[val:val+size]
        # Build relocation map for this section
        rela_sec = elf.get_section_by_name('.rela' + sec.name)
        relas = {}
        if rela_sec:
            for r in rela_sec.iter_relocations():
                if val <= r['r_offset'] < val + size:
                    rsym = symtab.get_symbol(r['r_info_sym'])
                    relas[r['r_offset'] - val] = (rsym.name, r['r_addend'])
        # struct drm_ioctl_desc: u32 cmd, u32 flags, ptr func, ptr name (24 bytes)
        print(f"=== {sym} in {path.split('/')[-1]} ({size//24} entries) ===")
        for i in range(0, size, 24):
            cmd, flags = struct.unpack_from('<II', data, i)
            fn = relas.get(i+8, ('NULL', 0))
            if cmd != 0 or fn[0] != 'NULL':
                nr = cmd & 0xff
                sz = (cmd >> 16) & 0x3fff
                print(f"  idx={i//24:2d} nr=0x{nr:02x} cmd=0x{cmd:08x} size={sz:4d} flags=0x{flags:x} func={fn[0]}+0x{fn[1]:x}")

dump_ioctls("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko", "mtk_ioctls")
dump_ioctls("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko", "mtk_ioctls")
PY
