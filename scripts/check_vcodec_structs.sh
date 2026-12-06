#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. VENC 0x1000..0x21ff IPI IDs in A15 vs A16 ==="
python3 - <<'PY'
import subprocess, re
base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
for label, ko in [
    ("A15_VENC", f"{base}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc-v1.ko"),
    ("A16_VENC", f"{base}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc.ko"),
]:
    print(f"--- {label} ---")
    out = subprocess.check_output(["llvm-objdump-19", "-d", ko], text=True)
    cur_fn = "?"
    hits = {}
    for ln in out.splitlines():
        if ln.endswith(">:"):
            cur_fn = ln.split("<")[-1].split(">")[0]
            continue
        m = re.search(r"\b(?:mov|cmp)\s+w\d+,\s+#0x([0-9a-f]+)\b", ln)
        if m:
            v = int(m.group(1), 16)
            if (0x1000 <= v <= 0x11ff) or (0x2000 <= v <= 0x21ff) or (0x3000 <= v <= 0x31ff) or (0x4000 <= v <= 0x41ff):
                if any(k in cur_fn for k in ["vcp", "vcu", "ipi"]):
                    hits.setdefault(cur_fn, set()).add(v)
    for fn in sorted(hits):
        print(f"  {fn:32s}: {', '.join(f'0x{v:04x}' for v in sorted(hits[fn]))}")
PY

echo ""
echo "=== 2. Compare A15 vs A16 VDEC QUERY_CAP (0xA006 vs 0xA100) struct ==="
echo "--- A15 vdec_vcp_get_param around 0x9810..0x9960 ---"
llvm-objdump-19 -dr --start-address=0x9810 --stop-address=0x9950 "$BASE/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec-v1.ko"
echo "--- A16 vdec_vcp_get_param around 0x255e0..0x25624 & 0x25710..0x25880 ---"
llvm-objdump-19 -dr --start-address=0x25710 --stop-address=0x25880 "$BASE/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec.ko"
