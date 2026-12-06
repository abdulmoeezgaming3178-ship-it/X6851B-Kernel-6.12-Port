#!/usr/bin/env python3
"""
Build the reversible KernelSU-Next / Magisk vendor optimization module:
  X6851B-612-Vendor-Boost-v1.0.zip

Targets Infinix Note 40 Pro+ 5G (X6851B, MT6855) running XOS 15 (A12/VNDK 31
vendor) on our Linux 6.12.38 port (Newbies-kernel v26).

100% reversible: NEVER modifies the stock vendor_a partition. Every /vendor
file override is applied at post-fs-data via per-file SELinux-labeled
`mount --bind`, so disabling/uninstalling in KernelSU-Next Manager or deleting
`/data/adb/modules/x6851b_vendor_boost` in recovery restores stock /vendor
immediately on the next reboot.

Inputs (local gitignored donor/live pulls under stock_a16/vendor_extract/):
  - xos16_fw/   : Official XOS 16 (X6851B-16.3.0.130SP09) Wi-Fi/BT firmware
                  (2026-01-30, +5 months newer than stock XOS 15 2025-09-05)
  - live_etc/   : Exact live XOS 15 /vendor/etc files pulled from device
"""

import hashlib
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXTRACT = ROOT / "stock_a16" / "vendor_extract"
XOS16_FW = EXTRACT / "xos16_fw"
LIVE_ETC = EXTRACT / "live_etc"
LIVE_LIB = EXTRACT / "live_lib"
OUT_DIR = ROOT / "builds" / "vendor_boost_v1"
MOD_ID = "x6851b_vendor_boost"
STAGE = OUT_DIR / MOD_ID
ZIP_PATH = OUT_DIR / "X6851B-612-Vendor-Boost-v1.1.zip"
MANIFEST_PATH = OUT_DIR / "manifest.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.replace("\r\n", "\n").encode("utf-8")
    with open(path, "wb") as f:
        f.write(data)


def tune_thermal_core_json(src: Path) -> str:
    data = json.loads(src.read_text(encoding="utf-8"))
    for entry in data.get("game_list", []):
        fc = entry.get("fps_common", {})
        tc = fc.get("thermal_core", {})
        if "min_pcb_thermal_threshold" in tc:
            tc["min_pcb_thermal_threshold"] = 45
        fo = fc.get("frame_override", {}).get("param", {})
        if fo:
            fo["level_01"] = 1.0
            fo["level_02"] = 0.95
            fo["level_03"] = 0.90
        ph = fc.get("powerHal", {}).get("param", {})
        if ph:
            ph["level_01"] = 0.95
            ph["level_02"] = 0.85
            ph["level_03"] = 0.80
    out = json.dumps(data, indent=2) + "\n"
    # Validate round-trip
    json.loads(out)
    return out


def parse_int_list(val: str):
    return [int(x.strip()) for x in val.strip().strip("[]").split(",") if x.strip()]


def format_int_list(nums) -> str:
    return "[" + ", ".join(str(x) for x in nums) + "]"


def shift_thresholds_safe(vals, delta: int, cap: int):
    # Shift early steps up while keeping the entire ladder strictly increasing and <= cap
    out = [min(v + delta, cap) for v in vals]
    # Walk backwards to guarantee strict separation (at least 1000 mC = 1.0C between adjacent steps)
    for i in range(len(out) - 2, -1, -1):
        if out[i] >= out[i + 1]:
            out[i] = out[i + 1] - 1000
    assert all(out[i] < out[i + 1] for i in range(len(out) - 1)), f"Non-increasing thresholds: {out}"
    assert out[-1] <= cap, f"Threshold exceeds cap: {out}"
    return out


def lift_freq_floor(vals, floor_khz: int):
    # Lift overly aggressive sub-floor steps while keeping monotonically non-increasing
    out = [max(v, floor_khz) for v in vals]
    return out


def tune_thermal_conf(src: Path) -> str:
    name = src.name
    lines = src.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n")
    section = ""
    cluster = None
    out = []

    for line in lines:
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s
            cluster = None
            out.append(line)
            continue

        if section == "[thermalhal-threshold]":
            # STRICTLY preserve hardware SKIN severe/critical/emergency/shutdown limits
            out.append(line)
            continue

        if section == "[mtk-cpu-table-mapping]":
            if s.startswith("cluster="):
                cluster = int(s.split("=", 1)[1].strip())
                out.append(line)
                continue
            if s.startswith("threshold="):
                vals = parse_int_list(s.split("=", 1)[1])
                delta = 4000 if vals[0] <= 42000 else 3000
                # Cap well below emergency (58000); keep thermal_policy_12 conservative (+1500)
                if name == "thermal_policy_12.conf":
                    delta = 1500
                new_vals = shift_thresholds_safe(vals, delta, cap=56000)
                out.append(f"threshold= {format_int_list(new_vals)}")
                continue
            if s.startswith("freq="):
                vals = parse_int_list(s.split("=", 1)[1])
                if name == "thermal_policy_05.conf":
                    # Replace brutal 750/850 MHz stutter profile with smooth headroom
                    if cluster == 0 and len(vals) == 5:
                        new_vals = [1550000, 1450000, 1350000, 1250000, 1150000]
                    elif cluster == 1 and len(vals) == 6:
                        new_vals = [1850000, 1750000, 1650000, 1550000, 1450000, 1250000]
                    else:
                        new_vals = lift_freq_floor(vals, 1150000 if cluster == 0 else 1250000)
                else:
                    floor = 1100000 if cluster == 0 else 1200000
                    new_vals = lift_freq_floor(vals, floor)
                out.append(f"freq= {format_int_list(new_vals)}")
                continue

        if section == "[backlight-cooler]":
            if s.startswith("threshold="):
                vals = parse_int_list(s.split("=", 1)[1])
                delta = 4000 if vals[0] <= 44000 else 2000
                new_vals = shift_thresholds_safe(vals, delta, cap=53000)
                out.append(f"threshold= {format_int_list(new_vals)}")
                continue

        out.append(line)

    return "\n".join(out)


def tune_audio_policy_xml(src: Path) -> str:
    txt = src.read_text(encoding="utf-8").replace("\r\n", "\n")
    needle = "                <item>Built-In Back Mic</item>\n                <item>FM Tuner In</item>"
    repl = (
        "                <item>Built-In Back Mic</item>\n"
        "                <item>FM Tuner Out</item>\n"
        "                <item>FM Tuner In</item>"
    )
    assert needle in txt, "Expected FM Tuner In block in audio_policy_configuration.xml"
    txt = txt.replace(needle, repl, 1)
    ET.fromstring(txt)
    return txt


def tune_media_codecs_c2_xml(src: Path) -> str:
    txt = src.read_text(encoding="utf-8").replace("\r\n", "\n")

    # 1. XOS 16 h263 explicit limits (matches hardware decoder capability cleanly)
    h263_old = (
        '        <MediaCodec name="c2.mtk.h263.decoder" type="video/3gpp" >\n'
        '            <Alias name="OMX.MTK.VIDEO.DECODER.H263" />\n'
        '            <Limit name="size" min="128x96" max="1408x1152" />'
    )
    h263_new = (
        '        <MediaCodec name="c2.mtk.h263.decoder" type="video/3gpp" >\n'
        '            <Alias name="OMX.MTK.VIDEO.DECODER.H263" />\n'
        '            <Limit name="alignment" value="2x2" />\n'
        '            <Limit name="block-size" value="16x16" />\n'
        '            <Limit name="size" min="128x96" max="1408x1152" />\n'
        '            <!-- max 1408x1152@60 -->\n'
        '            <Limit name="block-count" range="48-6336" />\n'
        '            <Limit name="blocks-per-second" range="48-380160" />\n'
        '            <Limit name="bitrate" range="1-60000000" />'
    )
    assert h263_old in txt, "Expected c2.mtk.h263.decoder block"
    txt = txt.replace(h263_old, h263_new, 1)

    # 2. XOS 16 VP8 alignment 2x2 -> 1x1
    vp8_old = (
        '        <MediaCodec name="c2.mtk.vpx.decoder" type="video/x-vnd.on2.vp8" >\n'
        '            <Alias name="OMX.MTK.VIDEO.DECODER.VPX" />\n'
        '            <Limit name="alignment" value="2x2" />'
    )
    vp8_new = (
        '        <MediaCodec name="c2.mtk.vpx.decoder" type="video/x-vnd.on2.vp8" >\n'
        '            <Alias name="OMX.MTK.VIDEO.DECODER.VPX" />\n'
        '            <Limit name="alignment" value="1x1" />'
    )
    assert vp8_old in txt, "Expected c2.mtk.vpx.decoder block"
    txt = txt.replace(vp8_old, vp8_new, 1)

    # 3. XOS 16 AVC encoder min size 160x160 -> 160x128 & block-count 100 -> 80
    avc_old = (
        '        <MediaCodec name="c2.mtk.avc.encoder" type="video/avc" >\n'
        '            <Alias name="OMX.MTK.VIDEO.ENCODER.AVC" />\n'
        '            <Limit name="size" min="160x160" max="2560x1440" />\n'
        '            <Limit name="alignment" value="2x2" />\n'
        '            <Limit name="block-size" value="16x16" />\n'
        '             <!-- max 2560x1440@30 -->\n'
        '            <Limit name="block-count" range="100-14400" />\n'
        '            <Limit name="blocks-per-second" range="100-432000" />'
    )
    avc_new = (
        '        <MediaCodec name="c2.mtk.avc.encoder" type="video/avc" >\n'
        '            <Alias name="OMX.MTK.VIDEO.ENCODER.AVC" />\n'
        '            <Limit name="size" min="160x128" max="2560x1440" />\n'
        '            <Limit name="alignment" value="2x2" />\n'
        '            <Limit name="block-size" value="16x16" />\n'
        '             <!-- max 2560x1440@30 -->\n'
        '            <Limit name="block-count" range="80-14400" />\n'
        '            <Limit name="blocks-per-second" range="80-432000" />'
    )
    assert avc_old in txt, "Expected c2.mtk.avc.encoder block"
    txt = txt.replace(avc_old, avc_new, 1)

    # Note: c2.mtk.wma.decoder intentionally kept commented out (no WMA .so in A12 vendor)
    ET.fromstring(txt)
    return txt


def patch_libgf_hal_hbm(src: Path, dst: Path) -> None:
    """Redirect A12 Goodix FP HAL HBM sysfs path to Linux 6.12 tran_display node in-place."""
    raw = bytearray(src.read_bytes())
    old_path = b"/sys/devices/platform/soc/14017000.dsi/lcm_hbm_state\x00"
    new_path = b"/sys/kernel/tran_display/lcm_hbm_state\x00"
    assert len(new_path) <= len(old_path)
    padded_new = new_path + b"\x00" * (len(old_path) - len(new_path))
    count = raw.count(old_path)
    assert count == 1, f"Expected exactly 1 occurrence of old HBM path in libgf_hal.so, got {count}"
    off = raw.index(old_path)
    raw[off : off + len(old_path)] = padded_new
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(raw)
    assert dst.stat().st_size == src.stat().st_size


def build():
    if STAGE.exists():
        shutil.rmtree(STAGE)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)

    overlay_files = []  # (rel_under_vendor, secontext, desc)

    # 1. XOS 16 Wi-Fi & BT firmware (2026-01-30)
    fw_names = [
        ("WIFI_RAM_CODE_soc2_2_1b_1.bin", "XOS 16 MT6631 Wi-Fi FW 2026-01-30 (1b)"),
        ("WIFI_RAM_CODE_soc2_2_1c_1.bin", "XOS 16 MT6635 Wi-Fi FW 2026-01-30 (1c)"),
        ("soc2_2_ram_bt_1b_1_hdr.bin", "XOS 16 MT6631 Bluetooth FW 2026-01-30 (1b)"),
        ("soc2_2_ram_bt_1c_1_hdr.bin", "XOS 16 MT6635 Bluetooth FW 2026-01-30 (1c)"),
    ]
    for fname, desc in fw_names:
        src = XOS16_FW / fname
        assert src.is_file(), f"Missing XOS 16 firmware: {src}"
        dst = STAGE / "overlay" / "vendor" / "firmware" / fname
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        overlay_files.append((f"firmware/{fname}", "u:object_r:vendor_file:s0", desc))

    # 2. Thermal Core Game FPS Config
    tc_src = LIVE_ETC / "thermal_core_config.json"
    tc_dst = STAGE / "overlay" / "vendor" / "etc" / "dar_thermal_core" / "thermal_core_config.json"
    write_lf(tc_dst, tune_thermal_core_json(tc_src))
    overlay_files.append((
        "etc/dar_thermal_core/thermal_core_config.json",
        "u:object_r:vendor_configs_file:s0",
        "Game thermal headroom (40C->45C PCB threshold, softer frame_override & powerHal caps)",
    ))

    # 3. Thermal Daemon Policies (all 11 plaintext policies; SKIN safety limits preserved)
    thermal_names = [
        "thermal.conf",
        "thermal_policy_01.conf",
        "thermal_policy_03.conf",
        "thermal_policy_04.conf",
        "thermal_policy_05.conf",
        "thermal_policy_06.conf",
        "thermal_policy_07.conf",
        "thermal_policy_09.conf",
        "thermal_policy_10.conf",
        "thermal_policy_11.conf",
        "thermal_policy_12.conf",
    ]
    for tname in thermal_names:
        tsrc = LIVE_ETC / "thermal" / tname
        assert tsrc.is_file(), f"Missing live thermal conf: {tsrc}"
        tdst = STAGE / "overlay" / "vendor" / "etc" / "thermal" / tname
        write_lf(tdst, tune_thermal_conf(tsrc))
        overlay_files.append((
            f"etc/thermal/{tname}",
            "u:object_r:vendor_configs_file:s0",
            f"Tuned {tname} (+3..4C CPU/backlight headroom, hardware SKIN cutoffs untouched)",
        ))

    # 4. Audio Policy & Media Codecs C2 (verified XOS 16 refinements)
    ap_dst = STAGE / "overlay" / "vendor" / "etc" / "audio_policy_configuration.xml"
    write_lf(ap_dst, tune_audio_policy_xml(LIVE_ETC / "audio_policy_configuration.xml"))
    overlay_files.append((
        "etc/audio_policy_configuration.xml",
        "u:object_r:vendor_configs_file:s0",
        "XOS 16 FM Tuner Out attachedDevice routing fix (XML verified)",
    ))

    mc_dst = STAGE / "overlay" / "vendor" / "etc" / "media_codecs_c2.xml"
    write_lf(mc_dst, tune_media_codecs_c2_xml(LIVE_ETC / "media_codecs_c2.xml"))
    overlay_files.append((
        "etc/media_codecs_c2.xml",
        "u:object_r:vendor_configs_file:s0",
        "XOS 16 H263/VP8(1x1)/AVC(160x128) Codec2 capability fixes (XML verified)",
    ))

    # 4b. Goodix FOD Fingerprint Calibration HBM sysfs path fix (5.10 14017000.dsi -> 6.12 tran_display)
    gf_src = LIVE_LIB / "libgf_hal.so"
    assert gf_src.is_file(), f"Missing live libgf_hal.so: {gf_src}"
    gf_dst = STAGE / "overlay" / "vendor" / "lib64" / "libgf_hal.so"
    patch_libgf_hal_hbm(gf_src, gf_dst)
    overlay_files.append((
        "lib64/libgf_hal.so",
        "u:object_r:vendor_file:s0",
        "Fix Goodix FP calibration HBM sysfs path (/sys/kernel/tran_display/lcm_hbm_state)",
    ))

    # 5. module.prop
    write_lf(STAGE / "module.prop", """\
id=x6851b_vendor_boost
name=X6851B 6.12 Vendor Boost
version=v1.1
versionCode=110
author=Newbies-kernel
description=Reversible /vendor improvements for X6851B on Linux 6.12: XOS 16 Wi-Fi/BT firmware (2026-01-30), Direct PowerVR EGL + XOS 16 SurfaceFlinger timing, ZRAM Multi-Comp (lz4+zstd), Thermal/FPS headroom, Goodix FOD calibration HBM fix, Audio/Media polish, and vendor logger cleanup.
""")

    # 6. system.prop (applied early by ksud resetprop before SurfaceFlinger/audioserver start)
    write_lf(STAGE / "system.prop", """\
# X6851B 6.12 Vendor Boost - System/Vendor Properties
# Safe, reversible via KernelSU-Next Manager (zero conflict with Transsos15Ultra)

# 1. Direct PowerVR EGL (official XOS 16 default: bypasses MediaTek libGLES_meow.so wrapper)
ro.hardware.egl=mtk

# 2. Official XOS 16 MT6855 SurfaceFlinger timing (23ms -> 2ms min HWC duration, no GL backpressure stalls)
debug.sf.hwc.min.duration=2000000
debug.sf.enable_gl_backpressure=0

# 3. Outdoor AMOLED High Brightness Mode thermal headroom (44C -> 47C trigger)
ro.vendor.tran.hbm.thermal.temp.trig=47000
ro.vendor.tran.hbm.thermal.temp.clr=45000

# 4. AudioFlinger VERY_HIGH_QUALITY sinc resampler (verified in libaudioresampler.so)
af.resampler.quality=4

# 5. Prevent MediaTek connsyslogger daemon from launching (official consyslogger.rc guard)
vendor.connsysfw.exit=1
""")

    # 7. post-fs-data.sh (runs early before thermald, audioserver, media.c2, wlan/bt fw load, and memfusion zram init)
    bind_lines = []
    for rel, secontext, _ in overlay_files:
        bind_lines.append(f'bind_vendor_file "{rel}" "{secontext}"')
    bind_block = "\n".join(bind_lines)

    write_lf(STAGE / "post-fs-data.sh", f"""\
#!/system/bin/sh
# X6851B 6.12 Vendor Boost - post-fs-data hook
# Runs BEFORE thermald, audioserver, media.c2, wlan/bt FW load, and memfusion ZRAM init.

MODDIR=${{0%/*}}

# 1. Configure Linux 6.12 ZRAM Multi-Comp secondary algorithm (zstd) BEFORE memfusion initializes zram0
if [ -f /sys/block/zram0/initstate ] && [ "$(cat /sys/block/zram0/initstate 2>/dev/null)" = "0" ]; then
    if [ -w /sys/block/zram0/recomp_algorithm ]; then
        echo "algo=zstd priority=1" > /sys/block/zram0/recomp_algorithm 2>/dev/null
    fi
fi

# 1b. Grant system uid write access to Linux 6.12 tran_display HBM node for Goodix FP calibration
if [ -e /sys/kernel/tran_display/lcm_hbm_state ]; then
    chown system:system /sys/kernel/tran_display/lcm_hbm_state 2>/dev/null
    chmod 0666 /sys/kernel/tran_display/lcm_hbm_state 2>/dev/null
fi

# 2. SELinux-preserving per-file bind mounts onto /vendor (works on KSU-Next v3.4.2 without metamodule)
MOUNTED=0
FAILED=0

bind_vendor_file() {{
    REL="$1"
    CTX="$2"
    SRC="$MODDIR/overlay/vendor/$REL"
    DST="/vendor/$REL"
    if [ -f "$SRC" ] && [ -f "$DST" ]; then
        chown 0:0 "$SRC" 2>/dev/null
        chmod 0644 "$SRC" 2>/dev/null
        chcon "$CTX" "$SRC" 2>/dev/null
        if mount -o bind "$SRC" "$DST" 2>/dev/null; then
            MOUNTED=$((MOUNTED + 1))
        else
            FAILED=$((FAILED + 1))
        fi
    else
        FAILED=$((FAILED + 1))
    fi
}}

{bind_block}

echo "<6>X6851B_VENDOR_BOOST: post-fs-data complete (bound=$MOUNTED failed=$FAILED zram_recomp=$(cat /sys/block/zram0/recomp_algorithm 2>/dev/null | tr '\\n' ' '))" > /dev/kmsg 2>/dev/null || true
""")

    # 8. service.sh (runs after boot; unifies Linux 6.12 tuning + stops noisy loggers + ZRAM zstd recompression worker)
    write_lf(STAGE / "service.sh", """\
#!/system/bin/sh
# X6851B 6.12 Vendor Boost - late_start service hook

MODDIR=${0%/*}

# Wait for Android boot_completed + OEM init hooks
i=0
while [ "$(getprop sys.boot_completed)" != "1" ] && [ "$i" -lt 90 ]; do
    sleep 1
    i=$((i + 1))
done
sleep 15

# 1. Linux 6.12 kernel tuning (MGLRU, VM balance, fq_codel, UFS queue)
if [ -w /sys/kernel/mm/lru_gen/min_ttl_ms ]; then
    echo 1000 > /sys/kernel/mm/lru_gen/min_ttl_ms 2>/dev/null
fi
sysctl -w vm.swappiness=60 >/dev/null 2>&1
sysctl -w vm.vfs_cache_pressure=80 >/dev/null 2>&1
sysctl -w vm.watermark_scale_factor=50 >/dev/null 2>&1
sysctl -w vm.page-cluster=0 >/dev/null 2>&1
sysctl -w net.core.default_qdisc=fq_codel >/dev/null 2>&1

for q in /sys/block/sd[a-c]/queue /sys/block/dm-*/queue; do
    [ -d "$q" ] || continue
    [ -w "$q/iostats" ] && echo 0 > "$q/iostats" 2>/dev/null
    [ -w "$q/add_random" ] && echo 0 > "$q/add_random" 2>/dev/null
    [ -w "$q/read_ahead_kb" ] && echo 128 > "$q/read_ahead_kb" 2>/dev/null
done

# Ensure Goodix FP HAL (uid=system) can control 6.12 tran_display HBM state
if [ -e /sys/kernel/tran_display/lcm_hbm_state ]; then
    chown system:system /sys/kernel/tran_display/lcm_hbm_state 2>/dev/null
    chmod 0666 /sys/kernel/tran_display/lcm_hbm_state 2>/dev/null
fi

# 2. Cleanly stop always-on vendor/MTK background debug loggers (keeps aee crash reporter & logd intact)
for svc in tranlog vendor.tranlogconfig connsyslogger emdlogger mobile_log_d netdiag; do
    stop "$svc" >/dev/null 2>&1
done
# Silence kernel [TranMemoryInfo] periodic dmesg spam (tran_mm_collect.ko)
[ -w /proc/tran_mm_collect/kernel_log_enable ] && echo 0 > /proc/tran_mm_collect/kernel_log_enable 2>/dev/null
[ -w /sys/module/tran_mm_collect/parameters/emem_enable ] && echo 0 > /sys/module/tran_mm_collect/parameters/emem_enable 2>/dev/null

log -t X6851B_VENDOR_BOOST "Applied 6.12 tuning, silenced TranMemoryInfo spam, and stopped continuous vendor debug loggers"

# 3. Background Linux 6.12 ZRAM Multi-Comp (lz4 -> zstd) recompression worker
# Wait up to 90s for memfusion to bring zram0 online (initstate == 1)
j=0
while [ "$(cat /sys/block/zram0/initstate 2>/dev/null)" != "1" ] && [ "$j" -lt 90 ]; do
    sleep 2
    j=$((j + 1))
done

RECOMP_ALG=$(cat /sys/block/zram0/recomp_algorithm 2>/dev/null)
case "$RECOMP_ALG" in
    *zstd*)
        PIDFILE=/dev/.x6851b_zram_recomp.pid
        if [ -f "$PIDFILE" ]; then
            OLD_PID=$(cat "$PIDFILE" 2>/dev/null)
            [ -n "$OLD_PID" ] && kill "$OLD_PID" 2>/dev/null
        fi
        (
            echo $$ > "$PIDFILE"
            # Initial pass after boot settles: recompress lz4-incompressible huge pages with zstd
            sleep 45
            if [ -w /sys/block/zram0/recompress ]; then
                nice -n 19 sh -c 'echo "type=huge" > /sys/block/zram0/recompress' 2>/dev/null
                log -t X6851B_VENDOR_BOOST "ZRAM initial huge-page zstd recompression complete"
            fi
            # Periodic cold-page recompression every 30 min (mark idle -> wait 15 min -> recompress still-idle pages)
            while true; do
                sleep 900
                ORIG_SZ=$(awk '{print $1}' /sys/block/zram0/mm_stat 2>/dev/null)
                if [ -n "$ORIG_SZ" ] && [ "$ORIG_SZ" -gt 67108864 ]; then
                    echo all > /sys/block/zram0/idle 2>/dev/null
                    sleep 900
                    nice -n 19 sh -c 'echo "type=idle" > /sys/block/zram0/recompress' 2>/dev/null
                    nice -n 19 sh -c 'echo "type=huge" > /sys/block/zram0/recompress' 2>/dev/null
                    echo 1 > /sys/block/zram0/compact 2>/dev/null
                else
                    sleep 900
                fi
            done
        ) >/dev/null 2>&1 &
        ;;
    *)
        log -t X6851B_VENDOR_BOOST "ZRAM recomp_algorithm not active ($RECOMP_ALG); skipping recompress loop"
        ;;
esac
""")

    # 9. customize.sh + Magisk/KSU-Next update-binary / updater-script
    write_lf(STAGE / "customize.sh", """\
#!/system/bin/sh
ui_print "========================================="
ui_print "  X6851B 6.12 Vendor Boost v1.0"
ui_print "========================================="
ui_print "- XOS 16 Wi-Fi & BT firmware (2026-01-30)"
ui_print "- Direct PowerVR EGL + XOS 16 SF timing"
ui_print "- Linux 6.12 ZRAM Multi-Comp (lz4 + zstd)"
ui_print "- Thermal & game FPS headroom (safe limits)"
ui_print "- Audio/Codec2 fixes + logger cleanup"
ui_print "-----------------------------------------"
set_perm_recursive "$MODPATH" 0 0 0755 0644
set_perm "$MODPATH/post-fs-data.sh" 0 0 0755
set_perm "$MODPATH/service.sh" 0 0 0755
ui_print "Done! Reboot to activate all upgrades."
""")

    meta_dir = STAGE / "META-INF" / "com" / "google" / "android"
    write_lf(meta_dir / "updater-script", "#MAGISK\n")
    write_lf(meta_dir / "update-binary", """\
#!/sbin/sh
umask 022
ui_print() { echo "$1"; }
OUTFD=$2
ZIPFILE=$3
if [ -f /data/adb/magisk/util_functions.sh ]; then
    . /data/adb/magisk/util_functions.sh
    install_module
    exit 0
fi
ui_print "Install this zip via KernelSU-Next Manager or Magisk Manager."
exit 1
""")

    # Package ZIP cleanly (POSIX forward slashes)
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    manifest_entries = []
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(STAGE.rglob("*")):
            if p.is_file():
                arc = p.relative_to(STAGE).as_posix()
                zf.write(p, arc)
                manifest_entries.append({
                    "path": arc,
                    "size": p.stat().st_size,
                    "sha256": sha256_file(p),
                })

    manifest = {
        "module_id": MOD_ID,
        "version": "v1.1",
        "target_device": "Infinix_X6851B (MT6855 / Dimensity 7020)",
        "target_kernel": "6.12.38-android16-5-Newbies-kernel (v26)",
        "zip_name": ZIP_PATH.name,
        "zip_size": ZIP_PATH.stat().st_size,
        "zip_sha256": sha256_file(ZIP_PATH),
        "overlay_count": len(overlay_files),
        "overlays": [
            {"vendor_path": f"/vendor/{rel}", "secontext": ctx, "description": desc}
            for rel, ctx, desc in overlay_files
        ],
        "files": manifest_entries,
    }
    write_lf(MANIFEST_PATH, json.dumps(manifest, indent=2) + "\n")

    print(f"Built: {ZIP_PATH} ({ZIP_PATH.stat().st_size:,} B)")
    print(f"SHA256: {manifest['zip_sha256']}")
    print(f"Overlay files: {len(overlay_files)}")
    for rel, ctx, desc in overlay_files:
        print(f"  /vendor/{rel:46s} [{ctx}] - {desc}")


if __name__ == "__main__":
    build()
