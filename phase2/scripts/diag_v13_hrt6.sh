#!/usr/bin/env bash
set -euo pipefail
echo "=== 1. mtk_drm_ioctl defs in headers ==="
grep -rn "LAYERING_RULE" /root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/ 2>/dev/null | head -n 40 || true
echo "=== 2. copy_layer_info_to_user in mtk_layering_rule_base.c ==="
python3 - <<'PY'
with open("/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2/mtk_layering_rule_base.c") as f:
    lines = f.readlines()
for idx, l in enumerate(lines):
    if "copy_layer_info_to_user(" in l and l.startswith("static "):
        print("".join(f"{i+1:5d}: {lines[i]}" for i in range(idx, min(idx+85, len(lines)))))
        break
PY
echo "=== 3. Dump mtk_ioctls table in A15 and A16 ==="
python3 - <<'PY'
import subprocess, struct

def dump_mtk_ioctls(path):
    print(f"\n--- {path.split('/')[-1]} ---")
    out = subprocess.check_output(["llvm-objdump-19", "-s", "-r", "-j", ".rodata", "-j", ".data", "-j", ".data.rel.ro", path], text=True)
    # Instead use readelf -sW, readelf -SW, readelf -rW
    syms = subprocess.check_output(["llvm-readelf-19", "-sW", path], text=True)
    mtk_sym = None
    for line in syms.splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[7] == "mtk_ioctls":
            mtk_sym = (int(parts[1], 16), int(parts[2], 0), int(parts[6]))
            break
    if not mtk_sym:
        print("mtk_ioctls not found")
        return
    val, sz, shndx = mtk_sym
    secs = subprocess.check_output(["llvm-readelf-19", "-SW", path], text=True)
    sec_name, sec_off = None, None
    for line in secs.splitlines():
        m = line.strip()
        if m.startswith(f"[{shndx:2d}]") or m.startswith(f"[{shndx}]"):
            parts = m.split("]", 1)[1].split()
            sec_name = parts[0]
            sec_off = int(parts[3], 16)
            break
    print(f"mtk_ioctls in {sec_name} (shndx={shndx}) val=0x{val:x} sz={sz} ({sz//24} entries)")
    with open(path, "rb") as f:
        f.seek(sec_off + val)
        raw = f.read(sz)
    relas_out = subprocess.check_output(["llvm-readelf-19", "-rW", path], text=True)
    in_sec = False
    relas = {}
    for line in relas_out.splitlines():
        if line.startswith("Relocation section "):
            in_sec = (f"'.rela{sec_name}'" in line)
            continue
        if in_sec:
            parts = line.split()
            if len(parts) >= 5:
                try:
                    off = int(parts[0], 16)
                    if val <= off < val + sz:
                        relas[off - val] = " ".join(parts[4:])
                except ValueError:
                    pass
    for i in range(0, sz, 24):
        cmd, flags = struct.unpack_from("<II", raw, i)
        fn = relas.get(i + 8, "NULL")
        if cmd != 0 or fn != "NULL":
            nr = cmd & 0xff
            isz = (cmd >> 16) & 0x3fff
            idx = i // 24
            mark = " <<< MISMATCH IDX!" if (nr - 0x40) != idx else ""
            print(f"  [{idx:2d}] nr=0x{nr:02x} cmd=0x{cmd:08x} size={isz:4d} flags=0x{flags:x} func={fn}{mark}")

dump_mtk_ioctls("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek-drm.ko")
dump_mtk_ioctls("/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/extracted_ramdisk.cpio/lib/modules/mediatek_drm_v1.ko")
PY
