import os, subprocess

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0027_v18_root"

def su_script(script, timeout=25):
    p = subprocess.run(["adb", "shell", "su"], input=script + "\nexit\n", capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")

# 1. drm_a12_compat params + brightness + ccci_dump + storage
s1 = su_script("""
echo "=== 1. drm_a12_compat parameters ==="
for f in /sys/module/drm_a12_compat/parameters/*; do
  echo "$(basename "$f")=$(cat "$f" 2>&1)"
done

echo "=== 2. Brightness sysfs ==="
for f in brightness max_brightness max_hw_brightness min_brightness min_hw_brightness logic_max_brightness; do
  echo "$f=$(cat /sys/class/leds/lcd-backlight/$f 2>&1)"
done

echo "=== 3. Storage & MediaProvider ==="
getprop sys.boot_completed
sm list-volumes all 2>&1
mount | grep -iE 'fuse|emulated|storage|data/media'
ls -la /data/media/0/DCIM 2>&1 | head -n 10

echo "=== 4. CCCI /proc/ccci_dump & /sys/kernel/ccci/mdsys ==="
ls -la /proc/ccci* /sys/kernel/ccci/mdsys/ 2>&1
for f in /sys/kernel/ccci/mdsys/*; do
  echo "$(basename "$f")=$(cat "$f" 2>&1 | head -c 160)"
done
head -c 6000 /proc/ccci_dump 2>&1 || true
""")
open(os.path.join(OUT, "10_params_brt_ccci.txt"), "w", encoding="utf-8", newline="\n").write(s1)
print(s1[:3800])

# 2. Live debuggerd -b for sensors@2.0, camerahalserver, cameraserver, vold
s2 = su_script("""
for name in android.hardware.sensors@2.0-service.multihal-mediatek camerahalserver cameraserver vold; do
  p=$(pidof "$name" | awk '{print $1}')
  echo "================ debuggerd $name (pid=$p) ================"
  if [ -n "$p" ]; then
    timeout 6 debuggerd -b "$p" 2>&1 | head -n 95
  fi
done
""", timeout=35)
open(os.path.join(OUT, "11_debuggerd_all.txt"), "w", encoding="utf-8", newline="\n").write(s2)
print("\n[Saved 11_debuggerd_all.txt:", len(s2), "bytes]")
