#!/usr/bin/env python3
import sys, subprocess, pathlib, struct

if len(sys.argv) < 2:
    print("Usage: pull_expdb_pstore.py <out_dir>")
    sys.exit(1)

out_dir = pathlib.Path(sys.argv[1])
out_dir.mkdir(parents=True, exist_ok=True)
ip_dir = out_dir / "ipanic"
ip_dir.mkdir(exist_ok=True)

def sh(cmd):
    return subprocess.run(["adb", "shell", cmd], capture_output=True, text=True).stdout

print("ADB devices:", subprocess.run(["adb", "devices"], capture_output=True, text=True).stdout.strip())
print("pstore ls:\n" + sh("ls -la /sys/fs/pstore/").strip())

# 1. Pull all files from /sys/fs/pstore/
for line in sh("ls /sys/fs/pstore/").splitlines():
    fn = line.strip()
    if not fn:
        continue
    raw = subprocess.run(["adb", "exec-out", f"cat /sys/fs/pstore/{fn}"], capture_output=True).stdout
    (out_dir / f"pstore_{fn}").write_bytes(raw)
    has_612 = b"6.12" in raw
    print(f"  Pulled pstore_{fn}: {len(raw):,} B, has 6.12? {has_612}")

# 2. Pull first 12MB and tail 4MB of expdb
exp_head = subprocess.run(
    ["adb", "exec-out", "dd if=/dev/block/by-name/expdb bs=1048576 count=12 2>/dev/null"],
    capture_output=True,
).stdout
(out_dir / "expdb_head_12mb.bin").write_bytes(exp_head)
print(f"  Pulled expdb_head_12mb.bin: {len(exp_head):,} B, magic={exp_head[:4].hex()}")

exp_tail = subprocess.run(
    ["adb", "exec-out", "dd if=/dev/block/by-name/expdb bs=1048576 skip=124 count=4 2>/dev/null"],
    capture_output=True,
).stdout
(out_dir / "expdb_tail_4mb.bin").write_bytes(exp_tail)
print(f"  Pulled expdb_tail_4mb.bin: {len(exp_tail):,} B")

# 3. Parse AEE ipanic header if present (0xaee0dead)
magic = struct.unpack_from("<I", exp_head, 0)[0]
print(f"  expdb[0] magic = 0x{magic:08x}")
if magic == 0xaee0dead:
    for i in range(64):
        off = 0x20 + i * 64
        name_b, rid, valid, doff, used, total, enc, raw_f, comp = struct.unpack_from("<32sIIIIIIII", exp_head, off)
        name = name_b.split(b"\x00")[0].decode("utf-8", errors="replace")
        if not name or valid == 0:
            continue
        print(f"  IPANIC[{i:2d}] {name:30s} off=0x{doff:x} used={used:,} total={total:,}")
        if doff + used <= len(exp_head) and used > 0:
            blob = exp_head[doff:doff + used]
            (ip_dir / f"{name}.bin").write_bytes(blob)
            if name == "SYS_PSTORE_RAW":
                print(f"    SYS_PSTORE_RAW has 6.12? {b'6.12' in blob}")
                # Extract console-ramoops and pmsg-ramoops from SYS_PSTORE_RAW if readable
                # Note: ramoops in MTK starts with console or dmesg blocks; also scan for 6.12 text
                lines = [l for l in blob.decode("utf-8", errors="replace").splitlines() if "Linux version" in l]
                print(f"    SYS_PSTORE_RAW Linux version hits: {lines[:3]}")
