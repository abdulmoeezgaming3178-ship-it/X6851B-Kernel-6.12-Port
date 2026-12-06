import os, re, sys

path = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0000_v17_reboot\expdb_v17.bin"
out_txt = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0000_v17_reboot\expdb_strings.txt"
data = open(path, "rb").read()
print("expdb size:", len(data), "nonzero prefix:", any(data[:4096]))

# Find all printable ASCII runs >= 12 chars
runs = [m.group(0).decode("ascii", errors="ignore") for m in re.finditer(rb"[\x20-\x7e\t\r\n]{16,}", data)]
full = "\n".join(runs)
open(out_txt, "w", encoding="utf-8", newline="\n").write(full)
print("Total extracted text bytes:", len(full))

lines = [l for l in full.splitlines() if l.strip()]
print("Total lines:", len(lines))

# Search for panic / Oops / BUG / CFI / Call trace / pc : / drm_a12_compat / mtk_leds / tc_battery / ccci
hits = []
for idx, l in enumerate(lines):
    if re.search(r"Kernel panic|Unable to handle|Internal error|Oops|BUG:|CFI failure|Call trace:|pc\s*:|lr\s*:|drm_a12_compat|ccci|mtk_leds|mtk_gauge|tc_battery|mt_charger|reboot|Restarting|watchdog|KE|Exception|Backtrace|HWT|WDT", l, re.I):
        hits.append((idx, l))

print(f"=== KEY HITS ({len(hits)}) ===")
for idx, l in hits[:80]:
    print(f"[{idx}] {l[:200]}")

print("\n=== LAST 80 KERNEL-LIKE LINES ===")
klines = [l for l in lines if re.search(r"\[\s*\d+\.\d+\]", l)]
for l in klines[-80:]:
    print(l[:200])
