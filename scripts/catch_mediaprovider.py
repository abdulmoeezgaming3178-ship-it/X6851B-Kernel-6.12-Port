import subprocess, time

# Capture live MediaProvider / FuseDaemon / vold / AndroidRuntime / crash / audit for 12 seconds (excluding VPUD)
p = subprocess.Popen(
    ["adb", "shell", "logcat -b main -b system -b crash -T 1 *:W MediaProvider:V FuseDaemon:V StorageSessionController:V StorageManagerService:V vold:V ExternalStorage:V CameraService:V camerahalserver:V mtkcam-dev3:V VPUD:S"],
    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace"
)
time.sleep(13)
p.terminate()
try:
    out, err = p.communicate(timeout=3)
except Exception:
    p.kill()
    out, err = p.communicate()

out_path = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify\26_live_mediaprovider.txt"
open(out_path, "w", encoding="utf-8", newline="\n").write(out)
lines = [l for l in out.splitlines() if "VPUD" not in l]
print(f"Captured {len(lines)} lines:")
for l in lines[:120]:
    print(l)
