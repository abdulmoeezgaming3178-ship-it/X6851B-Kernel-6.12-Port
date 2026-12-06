import subprocess

def su(script, timeout=12):
    p = subprocess.run(["adb", "shell", "su"], input=script + "\nexit\n", capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout + (("\n[ERR]\n" + p.stderr) if p.stderr else "")

print(su("""
echo "=== 1. Fast ps sorted by CPU ==="
ps -A -o pid,pcpu,user,args --sort=-pcpu | head -n 15
echo "=== 2. Check /proc/devices & /dev/fm* ==="
grep -iE 'fm|elliptic|hf_|vcu|tnek|488|491|193' /proc/devices /proc/misc 2>&1
ls -la /dev/fm* /dev/elliptic* 2>&1
echo "=== 3. Check fmradio_drv / elliptic kernel stack in sensors@2.0 ==="
p=$(pidof android.hardware.sensors@2.0-service.multihal-mediatek | awk '{print $1}')
echo "sensors pid=$p"
for t in /proc/$p/task/*; do
  tid=$(basename "$t")
  c=$(cat "$t/comm" 2>/dev/null)
  st=$(grep '^State:' "$t/status" 2>/dev/null | awk '{print $2}')
  echo "tid=$tid $c state=$st"
  if [ "$st" = "R" ] || [ "$tid" = "1241" ] || [ "$tid" = "1319" ] || [ "$tid" = "1321" ]; then
    cat "$t/stack" 2>/dev/null | head -n 8
  fi
done
echo "=== 4. Check md1img_a check header (first 512B strings) ==="
head -c 512 /dev/block/by-name/md1img_a | strings | head -n 20
"""))
