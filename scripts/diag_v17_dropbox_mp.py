import subprocess, os

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify"

def sh(cmd, timeout=15):
    try:
        p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[ERR] " + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

print("=== 1. Recent dropbox entries ===")
db = sh("dumpsys dropbox | tail -n 60")
open(os.path.join(OUT, "40_dropbox.txt"), "w", encoding="utf-8").write(db)
print(db)

print("=== 2. Print latest ANR / WTF / watchdog from dropbox (today 2026-12-06) ===")
db2 = sh("dumpsys dropbox --print 2026-12-06 | head -n 160")
open(os.path.join(OUT, "41_dropbox_today.txt"), "w", encoding="utf-8").write(db2)
print(db2[:3000])

print("=== 3. /sys/kernel/ccci & /proc/device-tree/chosen ===")
cc = sh("ls -la /sys/kernel/ccci/ 2>&1; for f in /sys/kernel/ccci/*; do [ -f \"$f\" ] && echo \"$f = $(cat \"$f\" 2>&1 | head -c 160)\"; done; echo '--- chosen ---'; ls -la /proc/device-tree/chosen/ 2>&1")
open(os.path.join(OUT, "42_ccci_chosen.txt"), "w", encoding="utf-8").write(cc)
print(cc)

print("=== 4. Watch MediaProvider PID specifically with logcat --pid ===")
# Grab current or newly spawned MediaProvider PID and print ALL log lines from it for 11s
mp_cmd = """
p=$(pidof com.google.android.providers.media.module | awk '{print $1}')
echo "Watching MediaProvider pid=$p"
timeout 11 logcat --pid="$p" -b main -b system -b crash 2>&1 || true
"""
mp = sh(mp_cmd, timeout=18)
open(os.path.join(OUT, "43_mp_pid_log.txt"), "w", encoding="utf-8").write(mp)
print(mp[:2500])
