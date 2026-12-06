import subprocess, pathlib
B = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port"
res = subprocess.run(["wsl", "-d", "Ubuntu-24.04", "--", "llvm-objdump-19", "-dr", "-j", ".init.text",
                      f"{B}/stock_a16/unpacked/vendor_dlkm/vendor_dlkm/lib/modules/hf_manager.ko"],
                     capture_output=True, text=True)
for l in res.stdout.splitlines():
    if any(k in l for k in ["CALL26", "hf_manager_fops", "chrdev", "cdev", "device_create", "class_create", ".bss", "major"]):
        print(l)
