import re, os, glob

wd = open(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify\dropbox\watchdog.txt", errors="ignore").read()

print("=== 1. ALL Cmd line headers in watchdog.txt ===")
for m in re.finditer(r"----- pid (\d+) at [^\n]+\nCmd line: ([^\n]+)", wd):
    print(f"  pid={m.group(1)} cmd={m.group(2)}")

print("\n=== 2. StorageManagerService / vold / Mount threads in watchdog.txt ===")
for m in re.finditer(r'"([^"]+)"[^\n]*\n((?:  [^\n]*\n){1,45})', wd):
    name, body = m.group(1), m.group(2)
    if any(k in name or k in body for k in ("StorageManager", "vold", "mount", "Camera", "camera", "sensor", "hf_manager", "Binder:")):
        if any(k in body for k in ("StorageManager", "IVold", "Camera", "ICamera", "hf_manager", "sensors")):
            print(f'--- Thread "{name}" ---')
            print(body[:1200])

print("\n=== 3. Check native dumps (camerahalserver, cameraserver, sensors, vold) in watchdog.txt ===")
parts = re.split(r"(?=----- pid \d+ at )", wd)
for part in parts:
    m = re.match(r"----- pid (\d+) at [^\n]+\nCmd line: ([^\n]+)", part)
    if m and any(k in m.group(2) for k in ("camera", "sensor", "vold", "media")):
        print(f"\n================ PID {m.group(1)}: {m.group(2)} ================")
        print(part[:3500])

print("\n=== 4. Check v16 logs for mount / emulated / storage ===")
for p in glob.glob(r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261205_2323_v16_612_STABLE\*"):
    txt = open(p, errors="ignore").read()
    hits = [l for l in txt.splitlines() if any(k in l for k in ("emulated", "MediaProvider", "FuseDaemon", "StorageManager", "sd_card", "/storage"))]
    if hits:
        print(f"  {os.path.basename(p)}: {len(hits)} hits, sample:", hits[:4])
