#!/usr/bin/env python3
"""Decode SYS_KERNEL_LOG from an MTK expdb binary dump."""
import sys, os, re, zlib

expdb_path = sys.argv[1]
out_path = sys.argv[2]
data = open(expdb_path, 'rb').read()
# Search for AEE db header or zlib chunks containing Linux 6.12 dmesg
# MTK expdb stores AEE_DB_ENTRY records; find zlib streams starting with 78 9c or 78 01 or 78 da
best = b''
for m in re.finditer(rb'\x78[\x01\x5e\x9c\xda]', data[:40 * 1024 * 1024]):
    pos = m.start()
    try:
        dec = zlib.decompress(data[pos:pos + 2 * 1024 * 1024])
    except Exception:
        continue
    if b'Linux version 6.12' in dec or b'MobiCore' in dec or b'Trustonic' in dec:
        if len(dec) > len(best):
            best = dec
print(f'Extracted best log stream: {len(best):,} bytes')
if best:
    open(out_path, 'wb').write(best)
    txt = best.decode('utf-8', 'replace')
    lines = txt.splitlines()
    print(f'Lines: {len(lines)}')
    for ln in lines:
        if any(k in ln for k in ('MobiCore', 'Trustonic', 'mcDrv', 'rpmb', 'trusted_mem', 'keymint', 'UBSAN')):
            print(' ', ln)
