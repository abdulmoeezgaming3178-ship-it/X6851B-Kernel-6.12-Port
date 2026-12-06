import subprocess

def su(script, timeout=15):
    p = subprocess.run(["adb", "shell", "su"], input=script + "\nexit\n", capture_output=True, text=True, timeout=timeout, errors="replace")
    return p.stdout + (("\n[ERR]\n" + p.stderr) if p.stderr else "")

print(su("""
echo "=== 1. Check loaded elliptic & fmradio & mtk_vcu modules ==="
grep -iE 'elliptic|fmradio|vcu|vcodec|vcp|tnek' /proc/modules
echo "=== 2. Check /sys/class/elliptic & /sys/class/fm ==="
ls -la /sys/class/elliptic* /sys/class/fm* /sys/dev/char/488:* 2>&1
readlink -f /sys/dev/char/488:0 /sys/dev/char/488:1 2>&1
echo "=== 3. Check md1img_a check header (offset of md_type & postfix) ==="
# Check /dev/block/by-name/md1img_a tail or mkimage header for MD_HEADER
python3 -V 2>/dev/null || true
strings /dev/block/by-name/md1img_a | grep -iE 'MOLY|NR15|NR16|LR12|LR13|MT6855|LWG|LTG|LWCG|ULTG|MD_HEADER|CHECK_HEADER' | head -n 20
"""))
# Also pull v3avpud.mt6855 and libvpudv3a_vcodec.so to inspect exact ioctls it sends!
subprocess.run(["adb", "shell", "su -c 'cp /vendor/bin/mt6855/v3avpud.mt6855 /data/local/tmp/ && cp /vendor/lib/mt6855/libvpudv3a_vcodec.so /data/local/tmp/ && chmod 644 /data/local/tmp/v3avpud.mt6855 /data/local/tmp/libvpudv3a_vcodec.so'"], check=False)
subprocess.run(["adb", "pull", "/data/local/tmp/v3avpud.mt6855", r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\analysis\v3avpud.mt6855"], check=False)
subprocess.run(["adb", "pull", "/data/local/tmp/libvpudv3a_vcodec.so", r"C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\analysis\libvpudv3a_vcodec.so"], check=False)
subprocess.run(["adb", "shell", "su -c 'rm -f /data/local/tmp/v3avpud.mt6855 /data/local/tmp/libvpudv3a_vcodec.so'"], check=False)
