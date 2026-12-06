#!/usr/bin/env python3
"""
Cross-platform Linux 6.12 GKI module ABI, UBSAN, and KCFI verifier.

Checks:
  1. `.gnu.linkonce.this_module` size == 1600 bytes (GKI 6.12 struct module ABI).
  2. All imported symbol CRCs (both legacy `__versions` and 6.12 `__version_ext_*`)
     exist in Module.symvers.stock612 with 0 missing and 0 mismatches.
  3. 0 UBSAN `brk #0x55xx` traps via llvm-objdump.
  4. Optional KCFI typeid validation (`--kcfi sym=hex32`).
"""
import argparse
import os
import re
import shutil
import struct
import subprocess
import sys


def load_symvers(path):
    sv = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.strip().split("\t")
            if len(parts) >= 2:
                sv[parts[1]] = int(parts[0], 16)
    return sv


def parse_elf_sections(data):
    e_shoff = struct.unpack_from("<Q", data, 40)[0]
    shent, shnum, shstrndx = struct.unpack_from("<HHH", data, 58)
    shs = [
        struct.unpack_from("<IIQQQQIIQQ", data, e_shoff + i * shent)
        for i in range(shnum)
    ]
    st = data[shs[shstrndx][4] : shs[shstrndx][4] + shs[shstrndx][5]]
    return {
        st[s[0] : st.find(b"\x00", s[0])].decode("ascii", "replace"): s for s in shs
    }


def extract_imports(data, secs):
    imports = {}
    if "__versions" in secs:
        s = secs["__versions"]
        for o in range(0, s[5], 64):
            crc = struct.unpack_from("<I", data, s[4] + o)[0]
            name = (
                data[s[4] + o + 8 : s[4] + o + 64]
                .split(b"\x00", 1)[0]
                .decode("ascii", "replace")
            )
            if name:
                imports[name] = crc
    if "__version_ext_names" in secs and "__version_ext_crcs" in secs:
        sn, sc = secs["__version_ext_names"], secs["__version_ext_crcs"]
        names = [
            x.decode("ascii", "replace")
            for x in data[sn[4] : sn[4] + sn[5]].split(b"\x00")
            if x
        ]
        crcs = struct.unpack_from(f"<{sc[5] // 4}I", data, sc[4])
        for n, c in zip(names, crcs):
            imports[n] = c
    return imports


def find_objdump(user_tool=None):
    for cand in [user_tool, "llvm-objdump-19", "llvm-objdump", "aarch64-linux-gnu-objdump"]:
        if cand and shutil.which(cand):
            return cand
    return None


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    default_symvers = os.path.join(repo_root, "phase2", "Module.symvers.stock612")

    ap = argparse.ArgumentParser()
    ap.add_argument("ko", help="Path to compiled .ko module")
    ap.add_argument("--symvers", default=default_symvers, help="Path to Module.symvers.stock612")
    ap.add_argument("--objdump", default=None, help="llvm-objdump binary path")
    ap.add_argument("--kcfi", action="append", default=[], help="Expected KCFI hash as symbol=hex32")
    ap.add_argument("--skip-objdump", action="store_true", help="Skip UBSAN/KCFI disassembly checks")
    args = ap.parse_args()

    sv = load_symvers(args.symvers)
    with open(args.ko, "rb") as f:
        data = f.read()
    secs = parse_elf_sections(data)

    tm_sz = secs[".gnu.linkonce.this_module"][5]
    print(f"Module: {os.path.basename(args.ko)} ({len(data):,} B)")
    print(f"  this_module size: {tm_sz} (expected 1600)")
    if tm_sz != 1600:
        sys.exit(f"ERROR: this_module size {tm_sz} != 1600")

    imports = extract_imports(data, secs)
    missing = [n for n in imports if n not in sv]
    mismatch = [(n, imports[n], sv[n]) for n in imports if n in sv and imports[n] != sv[n]]
    print(
        f"  Imports: {len(imports)} total | {len(missing)} missing | {len(mismatch)} mismatch"
    )
    if missing:
        print("  MISSING:", missing[:20])
    if mismatch:
        for n, got, want in mismatch[:20]:
            print(f"  MISMATCH: {n} got=0x{got:08x} want=0x{want:08x}")
    if missing or mismatch:
        sys.exit(1)

    if not args.skip_objdump:
        objdump = find_objdump(args.objdump)
        if not objdump:
            sys.exit("ERROR: llvm-objdump not found in PATH (pass --objdump or --skip-objdump)")
        dis = subprocess.check_output([objdump, "-d", args.ko], text=True)
        lines = dis.splitlines()
        ubsan = sum(1 for l in lines if "brk" in l and "#0x55" in l)
        print(f"  UBSAN brk #0x55 traps: {ubsan}")
        if ubsan != 0:
            sys.exit(f"ERROR: found {ubsan} UBSAN traps")

        for spec in args.kcfi:
            fn, want = spec.split("=", 1)
            want = want.lower().removeprefix("0x")
            found = None
            for idx, l in enumerate(lines):
                if f"<{fn}>:" in l:
                    for back in range(1, 5):
                        if idx - back < 0:
                            break
                        m = re.search(r"\.word\s+0x([0-9a-f]{8})", lines[idx - back])
                        if m:
                            found = m.group(1)
                            break
                    break
            if found != want:
                sys.exit(f"ERROR: KCFI mismatch for {fn}: got {found}, want {want}")
            print(f"  KCFI OK: {fn} = 0x{found}")

    print("  [PASS]")


if __name__ == "__main__":
    main()
