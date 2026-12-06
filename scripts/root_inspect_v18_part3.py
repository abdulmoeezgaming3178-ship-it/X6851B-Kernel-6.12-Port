import os, subprocess

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0027_v18_root"

def su_script(script, timeout=30):
    p = subprocess.run(["adb", "shell", "su"], input=script + "\nexit\n", capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")

# 1. Full /proc/ccci_dump + who holds /dev/fm, /dev/tnek, /dev/hf_manager, /dev/vcp + post-boot storage + camera
txt = su_script("""
echo "=== 1. FULL /proc/ccci_dump ==="
cat /proc/ccci_dump 2>&1

echo "=== 2. Who opened /dev/fm, /dev/tnek, /dev/hf_manager, /dev/vcp, /dev/fuse? ==="
ls -l /proc/[0-9]*/fd/* 2>/dev/null | grep -E '/dev/fm|/dev/tnek|/dev/hf_manager|/dev/vcp|/dev/fuse|/dev/kd_camera|/dev/camera'

echo "=== 3. Major/minor of /dev/fm, /dev/hf_manager, /dev/tnek ==="
ls -laZ /dev/fm /dev/hf_manager /dev/tnek /dev/vcp /dev/fuse 2>&1

echo "=== 4. Top CPU hogs right now ==="
top -b -n 1 -o %CPU,PID,USER,ARGS | head -n 22

echo "=== 5. Boot status, mount, sm volumes, /data/media/0 ==="
getprop sys.boot_completed
sm list-volumes all 2>&1
ls -la /data/media/0 2>&1 | head -n 20
mount | grep -iE 'fuse|emulated|storage|data/media'

echo "=== 6. Camera service & camerahalserver status ==="
dumpsys media.camera 2>&1 | head -n 45
""")
open(os.path.join(OUT, "12_ccci_fds_storage_cam.txt"), "w", encoding="utf-8", newline="\n").write(txt)
# Print summary sections
for sec in txt.split("=== "):
    if sec.strip():
        hdr = sec.splitlines()[0]
        print(f"\n=== {hdr} ===")
        print("\n".join(sec.splitlines()[1:45]))
