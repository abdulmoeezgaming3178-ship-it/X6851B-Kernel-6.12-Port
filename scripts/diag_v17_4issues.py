import os, subprocess

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify"

def adb_sh(cmd, timeout=12):
    try:
        p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

cmds = [
    ("20_brightness_sysfs", "for f in /sys/class/leds/lcd-backlight/*; do [ -f \"$f\" ] && echo \"$(basename $f)=$(cat $f 2>&1)\"; done; ls -la /sys/class/leds/"),
    ("21_storage_gallery", "mount | grep -iE 'fuse|sdcard|emulated|storage|data/media'; echo '--- /sdcard ---'; ls -la /sdcard /sdcard/DCIM /sdcard/Pictures 2>&1 | head -n 40; echo '--- vold/fuse/media ps ---'; ps -A | grep -iE 'vold|media\\.module|providers\\.media|fuse'; echo '--- storage props ---'; getprop | grep -iE 'fuse|sdcard|storage|emulated'"),
    ("22_camera_state", "ps -T -p $(pidof camerahalserver) 2>&1 | head -n 30; echo '--- cameraserver ---'; ps -T -p $(pidof cameraserver) 2>&1 | head -n 20; echo '--- camera props ---'; getprop | grep -i camera; echo '--- /dev/video /dev/kd_camera ---'; ls -laZ /dev/kd_camera* /dev/camera* /dev/v4l* /dev/video* /dev/media* 2>&1 | head -n 40"),
    ("23_modem_radio", "getprop | grep -iE 'md1|ril|sim|telephony|ccci|modem|radio|protocol1_rat' | head -n 60; echo '--- radio logcat ---'; logcat -d -b radio -t 60"),
    ("24_v3avpud_and_vcp", "ps -A | grep -iE 'vpu|vcp|vpud|mtk_vpu'; ls -laZ /dev/vpu* /dev/vcp* /dev/mtk_vcp* /dev/mdla* /dev/apusys* 2>&1; logcat -d -b events -t 40"),
    ("25_logcat_novpud", "logcat -d -b system -t 100 | grep -v VPUD | tail -n 80"),
]

for name, cmd in cmds:
    txt = adb_sh(cmd)
    open(os.path.join(OUT, f"{name}.txt"), "w", encoding="utf-8", newline="\n").write(txt)
    print(f"\n==================== {name} ====================\n{txt.strip()[:2200]}")
