#!/usr/bin/env bash
set -e
echo "=== Checking fdtoverlay / dtc / libfdt ==="
which dtc fdtoverlay 2>&1 || true
ldconfig -p | grep libfdt || true
ls -la /usr/bin/*fdt* /usr/lib/*/libfdt* 2>/dev/null || true

python3 - <<'PY'
import ctypes, struct, subprocess, os

V17 = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v17"
A15_LK_DTB = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/stock_a15/unpacked/lk/lk_dtb_0.dtb"
DTB_V17 = f"{V17}/dtb_v17.dtb"
DTBO_V17 = f"{V17}/dtbo_v17.dtbo"

# Find libfdt
lib = None
for cand in ["libfdt.so.1", "libfdt.so", "/usr/lib/x86_64-linux-gnu/libfdt.so.1"]:
    try:
        lib = ctypes.CDLL(cand)
        print("Loaded:", cand)
        break
    except OSError:
        pass

if lib is None:
    print("NO_LIBFDT")
    raise SystemExit(0)

lib.fdt_open_into.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
lib.fdt_open_into.restype = ctypes.c_int
lib.fdt_overlay_apply.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
lib.fdt_overlay_apply.restype = ctypes.c_int
lib.fdt_pack.argtypes = [ctypes.c_void_p]
lib.fdt_pack.restype = ctypes.c_int
lib.fdt_strerror.argtypes = [ctypes.c_int]
lib.fdt_strerror.restype = ctypes.c_char_p

for name, base_path in [("dtb_v17", DTB_V17), ("a15_lk_dtb_0", A15_LK_DTB)]:
    if not os.path.exists(base_path):
        print(f"SKIP {name}: missing {base_path}")
        continue
    base = open(base_path, "rb").read()
    ov = open(DTBO_V17, "rb").read()
    # Make generous buffer (4 MB)
    buf = ctypes.create_string_buffer(4 * 1024 * 1024)
    ov_buf = ctypes.create_string_buffer(ov, len(ov))
    rc = lib.fdt_open_into(base, buf, len(buf))
    assert rc == 0, f"{name}: fdt_open_into failed: {rc} ({lib.fdt_strerror(rc)})"
    rc = lib.fdt_overlay_apply(buf, ov_buf)
    if rc != 0:
        print(f"FAIL {name}: fdt_overlay_apply rc={rc} ({lib.fdt_strerror(rc).decode()})")
        raise SystemExit(1)
    rc = lib.fdt_pack(buf)
    assert rc == 0, f"{name}: fdt_pack failed: {rc}"
    totalsize = struct.unpack(">I", buf.raw[4:8])[0]
    merged_dtb = f"/tmp/merged_{name}.dtb"
    merged_dts = f"/tmp/merged_{name}.dts"
    open(merged_dtb, "wb").write(buf.raw[:totalsize])
    subprocess.run(["dtc", "-I", "dtb", "-O", "dts", "-q", "-o", merged_dts, merged_dtb], check=True)
    dts = open(merged_dts, "r", errors="replace").read()
    print(f"=== {name}: fdt_overlay_apply SUCCESS! merged size={totalsize:,} B ===")
    for needle in [
        "mtk_leds {",
        "mtk_gauge {",
        "\tbattery {",
        "\tmt_charger {",
        "tran_auto_test {",
        'cam1_enable_sensor = "gc32e1_mipi_raw";',
        "mtk-leds {",
        "mtk-gauge {",
        "single_100w_battery {",
        "tc_chgtype {",
        "tc_auto_test {",
        "gc32e1front_mipi_raw",
    ]:
        print(f"  contains {needle!r:44s}: {needle in dts}")
    # Check phandles inside /battery and /mt_charger and references to mt_charger phandle
    import re
    for node in ["battery", "mt_charger"]:
        m = re.search(rf'\n\t{node} \{{(.*?)\n\t\}};', dts, re.S)
        if m:
            body = m.group(1)
            bad = "0xffffffff" in body
            print(f"  /{node} found (len={len(body)}, has_0xffffffff={bad})")
            for line in body.splitlines():
                if any(k in line for k in ("compatible", "gauge", "charger", "phandle", "usb", "phys", "charger_type")):
                    print("    ", line.strip())
        else:
            print(f"  ERROR: /{node} NOT FOUND at root level!")
            raise SystemExit(1)
    # Check how many references to mt_charger's phandle exist in merged DTS
    m_ph = re.search(r'\n\tmt_charger \{.*?phandle = <(0x[0-9a-f]+)>;', dts, re.S)
    if m_ph:
        ph = m_ph.group(1)
        refs = [l.strip() for l in dts.splitlines() if ph in l and f"phandle = <{ph}>" not in l]
        print(f"  /mt_charger phandle={ph}, external refs ({len(refs)}):")
        for r in refs[:10]:
            print("    ", r)
    m_bph = re.search(r'\n\tbattery \{.*?phandle = <(0x[0-9a-f]+)>;', dts, re.S)
    if m_bph:
        ph = m_bph.group(1)
        refs = [l.strip() for l in dts.splitlines() if ph in l and f"phandle = <{ph}>" not in l]
        print(f"  /battery phandle={ph}, external refs ({len(refs)}):")
        for r in refs[:10]:
            print("    ", r)
PY
