import subprocess, time

def sh(cmd, timeout=15):
    try:
        p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[ERR] " + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

print("=== 1. Turn screen ON briefly (KEYCODE_WAKEUP) & read brightness at max slider (255) ===")
sh("input keyevent KEYCODE_WAKEUP")
time.sleep(0.5)
print("settings screen_brightness:", sh("settings get system screen_brightness").strip())
print("sysfs brightness:", sh("cat /sys/class/leds/lcd-backlight/brightness").strip(), "/", sh("cat /sys/class/leds/lcd-backlight/max_brightness").strip())

print("=== 2. Check MediaProvider startup (capture ONLY MediaProvider + AndroidRuntime + vold + Storage) ===")
# Wait for MediaProvider to respawn and filter strictly by tag (no spam!)
print(sh("timeout 12 logcat -b main -b system -b crash -T 1 *:S MediaProvider:V MediaProviderClient:V ModernMediaScanner:V FuseDaemon:V StorageSessionController:V StorageManagerService:V vold:V AndroidRuntime:E System.err:W libc:E art:W ActivityManager:W 2>&1 | head -n 120", timeout=20))

print("=== 3. Check dumpsys activity processes for media.module & vold ===")
print(sh("dumpsys activity processes com.google.android.providers.media.module | head -n 60"))
print("=== 4. Check kernel cmdline & /proc/filesystems & loaded fs modules ===")
print(sh("cat /proc/filesystems; echo '--- /proc/modules fs/fuse/tran ---'; grep -iE 'fuse|tran|fs|ext|f2fs|sdcard|esd|cam|imgsensor|vcp|vpu|ccci' /proc/modules 2>&1 || true"))
