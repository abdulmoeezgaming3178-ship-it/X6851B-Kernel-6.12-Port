#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

python3 - <<'PY'
import subprocess, re
base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

pairs = [
    ("A15_VDEC", f"{base}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec-v1.ko"),
    ("A16_VDEC", f"{base}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-dec.ko"),
    ("A15_VENC", f"{base}/stock_a15/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc-v1.ko"),
    ("A16_VENC", f"{base}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/mtk-vcodec-enc.ko"),
]

for label, ko in pairs:
    print(f"================ {label} ================")
    out = subprocess.check_output(["llvm-objdump-19", "-d", ko], text=True)
    cur_fn = "?"
    hits = {}
    for ln in out.splitlines():
        if ln.endswith(">:"):
            cur_fn = ln.split("<")[-1].split(">")[0]
            continue
        # Match mov wN, #0x[abcd][0123][0-9a-f]{2} or 0x[34][0123][0-9a-f]{2} or 0x[bcde]00x
        m = re.search(r"\b(?:mov|cmp)\s+w\d+,\s+#0x([0-9a-f]+)\b", ln)
        if m:
            v = int(m.group(1), 16)
            if (0xa000 <= v <= 0xa1ff) or (0xb000 <= v <= 0xb1ff) or (0xc000 <= v <= 0xc1ff) or (0xd000 <= v <= 0xd1ff) or (0x3000 <= v <= 0x31ff) or (0x4000 <= v <= 0x41ff):
                if any(k in cur_fn for k in ["vcp", "vcu", "ipi", "dec_", "enc_"]):
                    hits.setdefault(cur_fn, set()).add(v)
    for fn in sorted(hits):
        vals = ", ".join(f"0x{v:04x}" for v in sorted(hits[fn]))
        print(f"  {fn:32s}: {vals}")
PY
