import os, subprocess

OUT = r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\logs\run_20261206_0006_v17_verify"

def adb_sh(cmd, timeout=25):
    p = subprocess.run(["adb", "shell", cmd], capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout + (("\n[STDERR]\n" + p.stderr) if p.stderr else "")

sections = [
    ("10_postboot_state", "uptime; getprop sys.boot_completed; getprop vendor.mtk.md1.status; ip -br addr show wlan0; dumpsys bluetooth_manager | head -n 10"),
    ("11_camera_postboot", "ps -A | grep -i camera; echo '--- dumpsys media.camera ---'; dumpsys media.camera | head -n 100"),
    ("12_lights_log", "logcat -d -s android.hardware.lights-service.mediatek:V | tail -n 30"),
    ("13_camera_log", "logcat -d -s MtkCam/HalSensorList:V MtkCam/HalSensor:V mtkcam-dev3:V camerahalserver:V CameraService:V | tail -n 60"),
    ("14_ccci_log", "logcat -d -s ccci_mdinit:V ccci_fsd:V ccci_rpcd:V RILD:V RILC:V | tail -n 80"),
    ("15_dmesg_key", "dmesg 2>&1 | grep -iE 'drm_a12_compat|hf_manager|ccci_md_set_boot|imgsensor|mtk_leds|lights' | tail -n 60"),
    ("16_brightness_check", "cat /sys/class/leds/lcd-backlight/brightness; dumpsys display | grep -E 'mScreenState|mScreenBrightness|Display Power' | head -n 15"),
]

for name, cmd in sections:
    txt = adb_sh(cmd)
    open(os.path.join(OUT, f"{name}.txt"), "w", encoding="utf-8", newline="\n").write(txt)
    print(f"\n==================== {name} ====================\n{txt.strip()[:2500]}")
