import subprocess, os

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify"

def sh(cmd, timeout=15):
    try:
        p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[ERR] " + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

# 1. Check crash buffer!
print("=== 1. logcat -b crash ===")
crash = sh("logcat -d -b crash -t 80")
open(os.path.join(OUT, "30_crash.txt"), "w", encoding="utf-8").write(crash)
print(crash[:2000])

# 2. Check system buffer for StorageManager / MediaProvider / vold / UserController / Camera
print("=== 2. logcat -b system (Storage/User/Media/Camera) ===")
sysl = sh("logcat -d -b system | grep -iE 'StorageManager|StorageSession|vold|MediaProvider|media\\.module|UserController|unlock|emulated|fuse|sdcard|camera|Brightness|DisplayPower|lights' | head -n 120")
open(os.path.join(OUT, "31_system_filtered.txt"), "w", encoding="utf-8").write(sysl)
print(sysl[:2500])

# 3. Check ALL tags from MediaProvider's current/next PID over 11s
print("=== 3. Live logcat for MediaProvider + Storage + Fuse (VPUD silenced) ===")
live = sh("timeout 12 logcat -b main -b system -b crash -T 1 VPUD:S CameraManagerGlobal:S MtkRILJ:S IMS_RILA:S MwiRIL:S RILJ:S MTKSST:S *:V | grep -iE 'media|MediaProvider|Fuse|vold|Storage|sdcard|emulated|ContentProvider|ANR|Exception|Error|Denied|avc' | head -n 90", timeout=20)
open(os.path.join(OUT, "32_live_storage.txt"), "w", encoding="utf-8").write(live)
print(live[:2500])

# 4. Check brightness sysfs + settings
print("=== 4. Brightness sysfs + settings ===")
br = sh("settings get system screen_brightness; settings get system screen_brightness_mode; settings get system screen_brightness_float; cat /sys/class/leds/lcd-backlight/brightness /sys/class/leds/lcd-backlight/max_brightness /sys/class/leds/lcd-backlight/max_hw_brightness /sys/class/leds/lcd-backlight/logic_max_brightness 2>&1; dumpsys display | grep -iE 'brightness|nits|backlight|hbm|Doze' | head -n 35")
open(os.path.join(OUT, "33_brightness.txt"), "w", encoding="utf-8").write(br)
print(br[:2000])

# 5. Check /proc/1140 and /proc/2235 cmdline & state + ls /sys/class/leds/lcd-backlight
print("=== 5. Camera processes & /sys/class/leds/lcd-backlight ===")
cam = sh("ps -o pid,tid,stat,wchan:24,comm -T -p $(pidof camerahalserver) 2>&1; echo '---'; ps -o pid,tid,stat,wchan:24,comm -T -p $(pidof cameraserver) 2>&1; echo '--- leds files ---'; ls -la /sys/class/leds/lcd-backlight/")
open(os.path.join(OUT, "34_camera_wchan.txt"), "w", encoding="utf-8").write(cam)
print(cam[:2000])
