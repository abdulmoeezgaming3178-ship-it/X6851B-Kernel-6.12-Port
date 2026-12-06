import os, subprocess

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0027_v18_root"
os.makedirs(OUT, exist_ok=True)

def su(cmd, timeout=25):
    try:
        p = subprocess.run(["adb", "shell", "su", "-c", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

def sh(cmd, timeout=15):
    try:
        p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
        return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")
    except subprocess.TimeoutExpired:
        return "[TIMEOUT]"

print("=== 0. Verify root & system ===")
s0 = su("id; uname -a; uptime; getprop sys.boot_completed; getprop vendor.mtk.md1.status; getenforce; sm list-volumes all")
open(os.path.join(OUT, "00_root_sys.txt"), "w", encoding="utf-8", newline="\n").write(s0)
print(s0)

print("=== 1. drm_a12_compat telemetry ===")
s1 = su("for f in /sys/module/drm_a12_compat/parameters/*; do echo \"$(basename $f)=$(cat $f 2>&1)\"; done")
open(os.path.join(OUT, "01_drm_compat_params.txt"), "w", encoding="utf-8", newline="\n").write(s1)
print(s1)

print("=== 2. Brightness sysfs (all attrs!) ===")
s2 = su("for f in brightness max_brightness max_hw_brightness min_brightness min_hw_brightness logic_max_brightness; do echo \"$f=$(cat /sys/class/leds/lcd-backlight/$f 2>&1)\"; done")
open(os.path.join(OUT, "02_brightness.txt"), "w", encoding="utf-8", newline="\n").write(s2)
print(s2)

print("=== 3. Full dmesg dump ===")
dm = su("dmesg", timeout=30)
open(os.path.join(OUT, "03_dmesg_full.txt"), "w", encoding="utf-8", newline="\n").write(dm)
dmlines = dm.splitlines()
print(f"Captured {len(dmlines)} dmesg lines ({len(dm):,} bytes)")

# Save targeted dmesg slices
filters = {
    "04_dmesg_drm_hf_ccci.txt": ("drm_a12_compat", "hf_manager", "sensorhub", "ccci", "md_boot", "md_img", "rat"),
    "05_dmesg_camera_vcp.txt": ("imgsensor", "gc32e1", "camera", "isp", "vcp", "vpu", "ipi", "leds_mtk", "nt37703a"),
    "06_dmesg_storage_avc.txt": ("fuse", "f2fs", "tran_android_fs", "avc:", "denied", "vold", "emulated", "KernelSU"),
}
for fname, keys in filters.items():
    matched = [l for l in dmlines if any(k.lower() in l.lower() for k in keys)]
    open(os.path.join(OUT, fname), "w", encoding="utf-8", newline="\n").write("\n".join(matched))
    print(f"  {fname}: {len(matched)} lines")

print("=== 4. Kernel stacks + debuggerd for camerahalserver, cameraserver, sensors@2.0, vold ===")
stk_cmd = """
for name in camerahalserver cameraserver android.hardware.sensors@2.0-service.multihal-mediatek vold; do
  p=$(pidof "$name" | awk '{print $1}')
  echo "================ $name (pid=$p) ================"
  if [ -n "$p" ]; then
    for t in /proc/$p/task/*; do
      tid=$(basename "$t")
      comm=$(cat "$t/comm" 2>/dev/null)
      st=$(grep '^State:' "$t/status" 2>/dev/null | awk '{print $2,$3}')
      echo "--- tid=$tid ($comm) $st ---"
      cat "$t/stack" 2>/dev/null | head -n 12
    done
  fi
done
"""
s4 = su(stk_cmd, timeout=25)
open(os.path.join(OUT, "07_kernel_stacks.txt"), "w", encoding="utf-8", newline="\n").write(s4)
print(s4[:3500])

print("=== 5. debuggerd -b camerahalserver & cameraserver ===")
s5 = su("p=$(pidof camerahalserver | awk '{print $1}'); [ -n \"$p\" ] && timeout 8 debuggerd -b $p | head -n 120; echo '=== cameraserver ==='; p2=$(pidof cameraserver | awk '{print $1}'); [ -n \"$p2\" ] && timeout 8 debuggerd -b $p2 | head -n 100", timeout=25)
open(os.path.join(OUT, "08_camera_debuggerd.txt"), "w", encoding="utf-8", newline="\n").write(s5)
print(s5[:3000])

print("=== 6. /sys/kernel/ccci/* & ccci_mdinit logs ===")
s6 = su("ls -la /sys/kernel/ccci/ 2>&1; for f in /sys/kernel/ccci/*; do [ -f \"$f\" ] && echo \"$(basename $f)=$(cat $f 2>&1 | head -c 200)\"; done; echo '--- /proc/device-tree/chosen/atag,mdinfo ---'; ls -la /proc/device-tree/chosen/ 2>&1")
open(os.path.join(OUT, "09_ccci_root.txt"), "w", encoding="utf-8", newline="\n").write(s6)
print(s6[:2000])
