#!/bin/bash
set -e
BASE="/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"

echo "=== 1. Check ALL mtk_ipi_send / mtk_ipi_send_compl calls in A16 & A15 vcp / vcodec / mmqos / mmdvfs ==="
for mod in vcp.ko mtk-vcodec-dec.ko mtk-vcodec-enc.ko; do
    for ver in stock_a15 stock_a16; do
        p=$(find "$BASE/$ver" -name "$mod" | head -n 1)
        echo "--- $ver $mod ---"
        llvm-objdump-19 -dr "$p" | grep -B 8 "mtk_ipi_send" | grep -E "mov\s+w[13],|bl\s+.*|mtk_ipi_send|^[0-9a-f]+ <" | head -n 60 || true
    done
done

echo ""
echo "=== 2. Check VCP log / dmesg error before trigger_vcp_halt (check mtk-vcodec-enc/dec IPI IDs) ==="
python3 - <<'PY'
import subprocess, re
base = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
for ver in ["stock_a15", "stock_a16"]:
    for mod in ["mtk-vcodec-dec.ko", "mtk-vcodec-enc.ko", "vcp.ko"]:
        p = f"{base}/{ver}/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/{mod}"
        out = subprocess.check_output(["llvm-objdump-19", "-dr", p], text=True)
        lines = out.splitlines()
        cur_fn = "?"
        print(f"*** {ver} {mod} ***")
        for i, ln in enumerate(lines):
            if ln.endswith(">:"):
                cur_fn = ln.split("<")[-1].split(">")[0]
            if "R_AARCH64_CALL26\tmtk_ipi_send" in ln:
                ctx = [l.strip() for l in lines[max(0, i-12):i+1]]
                print(f"  in {cur_fn}:")
                for c in ctx:
                    if any(k in c for k in ["mov\tw1", "mov\tw3", "mov\tw4", "wzr", "mtk_ipi_send", "adrp"]):
                        print("    ", c)
PY
