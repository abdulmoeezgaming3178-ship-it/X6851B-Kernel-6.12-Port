#!/usr/bin/env bash
set -euo pipefail
HWC=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/hwcomposer.mtk_common.so

echo "=== 1. Symbols matching Hrt|Layering|queryValidLayer|setupHwcLayers ==="
llvm-nm-19 -C -D "$HWC" 2>/dev/null | grep -iE "Hrt|queryValidLayer|setupHwcLayers|Layering" | head -n 60 || true
llvm-nm-19 -C "$HWC" 2>/dev/null | grep -iE "Hrt|queryValidLayer|setupHwcLayers|Layering" | head -n 60 || true

echo "=== 2. Find string 'an error when hrt calculating' and xrefs, plus setupHwcLayers around 0xcfa1c ==="
python3 - <<'PY'
import subprocess, re

HWC = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/hwcomposer.mtk_common.so"
# Get all dynamic/static symbols with addresses
out = subprocess.check_output(["llvm-readelf-19", "-sW", HWC], text=True)
syms = []
for l in out.splitlines():
    parts = l.split()
    if len(parts) >= 8 and parts[3] == "FUNC":
        try:
            addr = int(parts[1], 16)
            sz = int(parts[2], 0)
            name = parts[7]
            if addr > 0:
                syms.append((addr, sz, name))
        except ValueError:
            pass
syms.sort()

def find_sym(name_sub):
    return [(a, s, n) for a, s, n in syms if name_sub in n]

for kw in ["queryValidLayer", "setupHwcLayers", "HrtCommon", "Hrt"]:
    matches = find_sym(kw)
    print(f"--- Sym matches for {kw}: {len(matches)} ---")
    for a, s, n in matches[:25]:
        print(f"  0x{a:x} (sz=0x{s:x}) {n}")
PY
