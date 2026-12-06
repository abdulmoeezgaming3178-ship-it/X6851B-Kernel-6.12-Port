#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Check dtbo_v18 & v17 merged_v17.dtb for scp recv-table/send-table ==="
grep -n -C 6 "recv-table" "$BASE/builds/phase1_stock612_v18/_work/dtbo_v18.dts" 2>/dev/null || echo "not in dtbo_v18.dts"
grep -n -C 6 "send-table" "$BASE/builds/phase1_stock612_v18/_work/dtbo_v18.dts" 2>/dev/null || echo "not in dtbo_v18.dts"
ls -la "$BASE/builds/phase1_stock612_v17/_work/" "$BASE/builds/phase1_stock612_v18/_work/" 2>/dev/null || true

echo ""
echo "=== 2. Check ALL DTBs inside stock_a16/unpacked/vendor_boot/dtb ==="
python3 - <<'PY'
import struct, subprocess, tempfile, os, re
p = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a16/unpacked/vendor_boot/dtb"
data = open(p, "rb").read()
pos = 0
idx = 0
while True:
    off = data.find(b"\xd0\x0d\xfe\xed", pos)
    if off < 0: break
    sz = struct.unpack_from(">I", data, off+4)[0]
    with tempfile.NamedTemporaryFile(suffix=".dtb", delete=False) as tf:
        tf.write(data[off:off+sz])
        tn = tf.name
    dts = subprocess.check_output(["dtc", "-I", "dtb", "-O", "dts", tn], stderr=subprocess.DEVNULL, text=True)
    os.unlink(tn)
    mod = re.search(r'model\s*=\s*"([^"]+)"', dts)
    rt = re.search(r"recv-table\s*=\s*<([^>]+)>;", dts)
    rt_cnt = len(rt.group(1).split()) if rt else 0
    has_39 = "0x39" in rt.group(1) if rt else False
    print(f"DTB[{idx}] off=0x{off:x} sz={sz} model={mod.group(1) if mod else '?'} recv_u32s={rt_cnt} has_0x39={has_39}")
    pos = off + sz
    idx += 1
PY

echo ""
echo "=== 3. Check builds/phase1_stock612_v17 vendor_boot dtb ==="
python3 - <<'PY'
import struct, subprocess, tempfile, os, re
p = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17/_work/verify_vb_v17/dtb"
if os.path.exists(p):
    data = open(p, "rb").read()
    pos = 0; idx = 0
    while True:
        off = data.find(b"\xd0\x0d\xfe\xed", pos)
        if off < 0: break
        sz = struct.unpack_from(">I", data, off+4)[0]
        with tempfile.NamedTemporaryFile(suffix=".dtb", delete=False) as tf:
            tf.write(data[off:off+sz])
            tn = tf.name
        dts = subprocess.check_output(["dtc", "-I", "dtb", "-O", "dts", tn], stderr=subprocess.DEVNULL, text=True)
        os.unlink(tn)
        mod = re.search(r'model\s*=\s*"([^"]+)"', dts)
        rt = re.search(r"recv-table\s*=\s*<([^>]+)>;", dts)
        rt_cnt = len(rt.group(1).split()) if rt else 0
        has_39 = "0x39" in rt.group(1) if rt else False
        print(f"v17 DTB[{idx}] off=0x{off:x} sz={sz} model={mod.group(1) if mod else '?'} recv_u32s={rt_cnt} has_0x39={has_39}")
        pos = off + sz; idx += 1
PY

echo ""
echo "=== 4. ccci_fsm_scp.ko fsm_scp_init0 tail ==="
llvm-objdump-19 -dr --disassemble-symbols=fsm_scp_init0 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/ccci_fsm_scp.ko" | tail -n 65

echo ""
echo "=== 5. Check A15 scp.ko recv/send pin tables in .data/.rodata ==="
llvm-nm-19 -S "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/scp.ko" | grep -iE "pin|recv|send|ipi|mbox" | head -n 40
