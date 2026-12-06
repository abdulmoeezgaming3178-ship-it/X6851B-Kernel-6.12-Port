import subprocess, time

def sh(cmd, timeout=15):
    try:
        p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[ERR] " + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

print("=== 1. dumpsys user ===")
print(sh("dumpsys user | head -n 45"))

print("=== 2. Watch MediaProvider PID live (all tags) ===")
# Wait for a fresh MediaProvider PID and capture ALL its logcat lines for 12s
pid = sh("pidof com.google.android.providers.media.module").strip().split()
pid = pid[0] if pid else ""
print("Current MediaProvider pid:", pid)
# Also capture any logcat lines mentioning media.module or fuse or storage or StorageSession (excluding VPUD)
print(sh("timeout 11 logcat -b main -b system -b crash -T 1 VPUD:S *:I | grep -iE 'media\\.module|MediaProvider|Fuse|StorageSession|StorageManager|vold|camera|camerahal|CameraService|ccci|UserController|unlock' | head -n 90", timeout=20))

print("=== 3. dumpsys activity service Storage / Media ===")
print(sh("dumpsys activity services com.google.android.providers.media.module | head -n 40"))

print("=== 4. lshal camera ===")
print(sh("lshal 2>&1 | grep -iE 'camera|radio|light|health|sensor|vibrator' | head -n 40"))
