import os, subprocess

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify"
os.makedirs(OUT, exist_ok=True)

def adb_sh(cmd, timeout=20):
    p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")

sections = [
    ("01_system", "uname -a; uptime; getprop sys.boot_completed; getprop vendor.mtk.md1.status; getprop ro.hardware; getenforce"),
    ("02_drm_compat_params", "for f in /sys/module/drm_a12_compat/parameters/*; do echo \"$(basename $f)=$(cat $f 2>&1)\"; done"),
    ("03_backlight_selinux", "ls -ldZ /sys/class/leds/lcd-backlight/ /sys/devices/platform/soc/soc:mtk_leds/leds/lcd-backlight /sys/class/leds/lcd-backlight/brightness 2>&1; echo brightness=$(cat /sys/class/leds/lcd-backlight/brightness 2>&1)/$(cat /sys/class/leds/lcd-backlight/max_brightness 2>&1)"),
    ("04_battery_dumpsys", "dumpsys battery; echo '--- power_supply ---'; ls -lZ /sys/class/power_supply/ 2>&1; ls -ldZ /sys/devices/platform/battery /sys/devices/platform/mt_charger/power_supply /sys/devices/platform/11b20000.i2c/i2c-*/11b20000.i2c:mt6375@34:mtk_gauge/power_supply 2>&1"),
    ("05_sensors", "dumpsys sensorservice | head -n 90"),
    ("06_camera", "ps -A | grep -iE 'camera|camerahal'; echo '--- media.camera ---'; dumpsys media.camera | head -n 90"),
    ("07_services_net_bt", "ip -br addr show wlan0 2>&1; dumpsys bluetooth_manager | head -n 12; ps -A | grep -iE 'light|health|sensor|camera|audio|finger|nfc|vibrator|ccci|ril'"),
    ("08_logcat_key", "logcat -d | grep -iE 'Lights id|lights-service|camerahal|MTK_SENSOR_INFO|sensorservice|hf_manager|ccci_mdinit|md1\\.status|Set md boot|FATAL EXCEPTION|SIGSEGV|tombstone' | tail -n 100"),
]

summary = []
for name, cmd in sections:
    txt = adb_sh(cmd)
    open(os.path.join(OUT, f"{name}.txt"), "w", encoding="utf-8", newline="\n").write(txt)
    summary.append(f"\n==================== {name} ====================\n{txt.strip()}")

# Also save full logcat for offline inspection
open(os.path.join(OUT, "logcat_full.txt"), "w", encoding="utf-8", newline="\n").write(adb_sh("logcat -d", timeout=30))
print("\n".join(summary))
