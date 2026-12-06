import subprocess

def su(script, timeout=15):
    p = subprocess.run(["adb", "shell", "su"], input=script + "\nexit\n", capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout + (("\n[ERR]\n" + p.stderr) if p.stderr else "")

print(su("""
echo "=== 1. Top 12 CPU threads right now ==="
top -H -b -n 1 -s 9 | head -n 20
echo "=== 2. /proc/devices for 488, 491, fm, elliptic ==="
grep -iE 'fm|elliptic|hf_|vcu|tnek|488|491' /proc/devices /proc/misc 2>&1
echo "=== 3. Who has /dev/fm* or major 193 or 488 open? ==="
ls -la /dev/fm* 2>&1
for p in /proc/[0-9]*; do
  ls -l "$p/fd/" 2>/dev/null | grep -iE '/dev/fm|/dev/elliptic|/dev/tnek|/dev/vcu' && echo "  PID=$(basename $p) COMM=$(cat $p/comm 2>/dev/null)"
done
echo "=== 4. Check kernel stack of sensors@2.0 tid 1241 (RunReader) ==="
ps -T -p $(pidof android.hardware.sensors@2.0-service.multihal-mediatek | awk '{print $1}') -o pid,tid,pcpu,stat,comm
echo "=== 5. Check /sys/kernel/ccci/lk_md & /proc/ccci_lp_mem & /dev/block/by-name/md1img_a header ==="
cat /sys/kernel/ccci/kcfg_setting
echo "--- A15 LK tag memory @ /proc/device-tree/chosen or ccci ---"
strings /sys/firmware/devicetree/base/soc/mddriver*/* 2>/dev/null | head -n 20 || true
"""))
