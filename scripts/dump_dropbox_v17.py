import subprocess, os

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify\dropbox"
os.makedirs(OUT, exist_ok=True)

def sh(cmd, timeout=15):
    p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout

entries = [
    ("watchdog", "dumpsys dropbox --print 2026-12-06 00:07:35 system_server_watchdog"),
    ("tombstone_0802", "dumpsys dropbox --print 2026-12-06 00:08:02 SYSTEM_TOMBSTONE"),
    ("anr_0901", "dumpsys dropbox --print 2026-12-06 00:09:01 system_app_anr"),
    ("anr_1854", "dumpsys dropbox --print 2026-12-06 00:18:54 system_app_anr"),
    ("anr_1859", "dumpsys dropbox --print 2026-12-06 00:18:59 data_app_anr"),
    ("last_kmsg", "dumpsys dropbox --print 2026-12-06 00:08:40 SYSTEM_LAST_KMSG"),
]

for name, cmd in entries:
    txt = sh(cmd)
    p = os.path.join(OUT, f"{name}.txt")
    open(p, "w", encoding="utf-8", newline="\n").write(txt)
    print(f"=== {name} ({len(txt)} bytes) ===")
    # Print key header + first stack
    lines = txt.splitlines()
    for l in lines[:45]:
        print(" ", l)
