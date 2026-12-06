import os, subprocess

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0027_v18_root"

def su(script, timeout=15):
    try:
        p = subprocess.run(["adb", "shell", "su"], input=script + "\nexit\n", capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

steps = [
    ("13a_sensors_fds", """
p=$(pidof android.hardware.sensors@2.0-service.multihal-mediatek | awk '{print $1}')
echo "sensors pid=$p"
ls -l /proc/$p/fd/ 2>&1
echo "--- /dev/elliptic* /dev/fm* /dev/vcu* /dev/video* ---"
ls -laZ /dev/elliptic* /dev/fm* /dev/vcu* /dev/vpu* /dev/mtk_vcu* /dev/vdec* /dev/venc* /dev/video* 2>&1
echo "--- /proc/misc ---"
cat /proc/misc | grep -iE 'fm|elliptic|tnek|vcp|vcu|fuse|hf'
"""),
    ("13b_mediaserver_c2", """
for name in mediaserver android.hardware.media.c2@1.2-mediatek-64b v3avpud; do
  p=$(pidof "$name" | awk '{print $1}')
  echo ">>> $name (pid=$p) <<<"
  if [ -n "$p" ]; then
    ls -l /proc/$p/fd/ 2>&1 | grep '/dev/' | head -n 20
    timeout 5 debuggerd -b "$p" 2>&1 | head -n 75
  fi
done
"""),
    ("13c_storage_mount", """
dumpsys mount 2>&1 | head -n 40
echo "--- /mnt /storage ---"
ls -la /storage /storage/emulated /mnt/user/0 /mnt/pass_through/0 /mnt/runtime/full 2>&1 | head -n 40
echo "--- MediaProvider pid & stack ---"
p=$(pidof com.google.android.providers.media.module | awk '{print $1}')
echo "MediaProvider pid=$p"
if [ -n "$p" ]; then
  for t in /proc/$p/task/*; do
    st=$(grep '^State:' "$t/status" 2>/dev/null | awk '{print $2,$3}')
    if echo "$st" | grep -qE 'D|R'; then
      echo "tid=$(basename $t) $(cat $t/comm) $st"
      cat "$t/stack" 2>/dev/null
    fi
  done
  timeout 5 debuggerd -b "$p" 2>&1 | head -n 70
fi
"""),
    ("13d_mount_test", """
logcat -b main -b system -c 2>/dev/null || true
timeout 6 sm mount 'emulated;0' 2>&1 || true
echo "--- logcat after sm mount ---"
logcat -d -b main -b system *:S vold:V StorageManagerService:V StorageSessionController:V MediaProvider:V FuseDaemon:V ExternalStorage:V | tail -n 60
"""),
]

for name, script in steps:
    out = su(script, timeout=22)
    open(os.path.join(OUT, f"{name}.txt"), "w", encoding="utf-8", newline="\n").write(out)
    print(f"\n==================== {name} ====================\n{out.strip()[:2600]}")
