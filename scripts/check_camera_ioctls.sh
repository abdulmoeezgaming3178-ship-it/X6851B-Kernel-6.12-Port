#!/bin/bash
A15_MOD=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules
A16_MOD=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules

echo "=== 1. Check if cameraisp headers exist in our checked-out repos or sparse-checkout camera_isp header ==="
python3 - "$A15_MOD" "$A16_MOD" <<'EOF'
import sys, subprocess, re
A15_MOD, A16_MOD = sys.argv[1], sys.argv[2]

def get_ioctls_in_fn(ko, sym):
    out = subprocess.check_output(['llvm-objdump', '-dr', f'--disassemble-symbols={sym}', ko], stderr=subprocess.DEVNULL).decode()
    # reconstruct 32-bit mov/movk pairs
    regs = {}
    vals = set()
    for line in out.splitlines():
        m1 = re.search(r'\bmov\s+w(\d+),\s+#0x([0-9a-f]+)', line)
        if m1:
            regs[m1.group(1)] = int(m1.group(2), 16)
            continue
        m2 = re.search(r'\bmovk\s+w(\d+),\s+#0x([0-9a-f]+),\s+lsl\s+#16', line)
        if m2:
            r = m2.group(1)
            if r in regs:
                v = regs[r] | (int(m2.group(2), 16) << 16)
                regs[r] = v
                vals.add(v)
    return sorted(vals)

for ko_name, sym_hint in [
    ('camera_isp.ko', 'ISP_ioctl'),
    ('camera_dip_isp6s.ko', 'DIP_ioctl'),
    ('camera_wpe_isp6s.ko', 'WPE_ioctl'),
    ('camera_mfb_isp6s.ko', 'MFB_ioctl'),
    ('camera_fdvt_isp51.ko', 'FDVT_ioctl'),
]:
    a15 = f'{A15_MOD}/{ko_name}'
    a16 = f'{A16_MOD}/{ko_name}'
    # find exact ioctl symbol name
    def find_sym(ko, hint):
        nm = subprocess.check_output(['llvm-nm', ko]).decode()
        for l in nm.splitlines():
            parts = l.split()
            if len(parts) == 3 and parts[2].lower() == hint.lower():
                return parts[2]
        for l in nm.splitlines():
            parts = l.split()
            if len(parts) == 3 and 'ioctl' in parts[2].lower() and 'compat' not in parts[2].lower() and '._' not in parts[2]:
                return parts[2]
        return None
    s15 = find_sym(a15, sym_hint)
    s16 = find_sym(a16, sym_hint)
    v15 = [v for v in get_ioctls_in_fn(a15, s15) if ((v >> 30) & 3) in (1,2,3) and 0x20 <= ((v >> 8) & 0xff) <= 0x7e] if s15 else []
    v16 = [v for v in get_ioctls_in_fn(a16, s16) if ((v >> 30) & 3) in (1,2,3) and 0x20 <= ((v >> 8) & 0xff) <= 0x7e] if s16 else []
    print(f"=== {ko_name}: A15={s15} ({len(v15)} cmds) vs A16={s16} ({len(v16)} cmds) ===")
    m15 = {( (v>>8)&0xff, v&0xff ): v for v in v15}
    m16 = {( (v>>8)&0xff, v&0xff ): v for v in v16}
    only15 = sorted(set(v15) - set(v16))
    only16 = sorted(set(v16) - set(v15))
    print(f"  Exact match: {len(set(v15) & set(v16))}, only_A15: {len(only15)}, only_A16: {len(only16)}")
    for v in only15[:15]:
        t, nr, sz = chr((v>>8)&0xff), v&0xff, (v>>16)&0x3fff
        a16_same_nr = [x for x in v16 if ((x>>8)&0xff)==ord(t) and (x&0xff)==nr]
        print(f"    A15-only: 0x{v:08x} ('{t}', nr=0x{nr:02x}, sz=0x{sz:x}) | A16 same nr: {[hex(x) for x in a16_same_nr]}")
    for v in only16[:10]:
        t, nr, sz = chr((v>>8)&0xff), v&0xff, (v>>16)&0x3fff
        print(f"    A16-only: 0x{v:08x} ('{t}', nr=0x{nr:02x}, sz=0x{sz:x})")
EOF
