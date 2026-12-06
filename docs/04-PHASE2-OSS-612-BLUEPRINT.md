# Phase 2 Blueprint & Reproducible OSS Linux 6.12 Build Guide (X6851B / MT6855)

This guide documents the completed open-source Linux 6.12 kernel module port for **Infinix Note 40 Pro+ 5G (`X6851B`, MediaTek MT6855)** running stock **XOS 15 (`X6851B-15.1.2.155`)**, including exact pinned upstream commits and the automated GitHub Actions CI pipeline.

---

## 1. Pinned Open-Source Donors & In-Tree Sources

| Component | Exact Pinned Source / Revision | Role in `v24` |
|---|---|---|
| **GKI 6.12.38 Core** | AOSP `https://android.googlesource.com/kernel/common` commit **`b575a0b6e647`** (`android16-6.12`, `6.12.38-android16-5-gb575a0b6e647-ab14355190-4k`) | Base KMI-matched GKI kernel; exact `.config` saved in `phase2/gki_612_stock.config` and symvers in `phase2/Module.symvers.stock612`. |
| **MT6855 6.12 Vendor Headers** | `MotorolaMobilityLLC/kernel-kernel_device_modules-6.12`, branch **`android-16-release-w1vo36.88-36-7`** (commit `803db3b`) | Provides VCP, VCU, SLBC, SMI, IOMMU, interconnect, DMA-heap, and GPU headers for out-of-tree KMI builds. |
| **`drm_a12_compat.ko`** | In-repo: `phase2/sources/drm_a12_compat/` (`drm_a12_compat.c`, `Kbuild`) | 14 runtime kprobe/DRM/sysfs compatibility bridges (HWC 2.3 layering rule + legacy DRM props, touch, CCCI MD header, `hf_manager`, `elliptic_ultrasound` neutralization, `camera_mem`, `/dev/camera-fdvt`, `/dev/mtk_mdp`, `/dev/aw8697_haptic`, `/dev/vcu` ioctls, `tnek`/utsname, and kernfs `setattr` + `__vfs_setxattr_noperm` SELinux relabeling for Active Halo & USB OTG). |
| **`mtk-vcodec-dec.ko` & `mtk-vcodec-enc.ko`** | In-repo: `phase2/sources/mtk_vcodec_v1/` (`Kbuild.dec`, `Kbuild.enc`, `compat_612/mtk_vcu.h`, `compat_612/vcp_a15_compat.h`) | Forward-ported MTK V4L2 v1 codec drivers aligned to stock 6.12 `mtk-vcu.ko` (`vcu_func` 14-ptr + `vcu_v4l2_callback_func` 4-ptr, verified KCFI typeids), MT6855 split-codec (`VDEC=VCP`, `VENC=VCU` 32-bit `dom[1]`), and refcounted `venc_encode_prepare`/`unprepare`. |
| **`mcDrvModule.ko` (Kinibi 510)** | In-repo: `phase2/sources/gud_510/510/` | Trustonic Kinibi `510` TEE driver compiled for GKI 6.12 so untouched A15 `tee_a` unwraps encrypted `/data` cleanly. |
| **`pvrsrvkm.ko` & `mtk_gpufreq_wrapper.ko`** | `MotorolaMobilityLLC/vendor-mediatek-kernel_modules-gpu` (`gpu_rgx/m1.15ED6070602`) + in-repo `phase2/sources/a15_gpufreq/` | PowerVR BXM-8-256 DDK `1.15` forward-ported to Linux 6.12 matching XOS 15's A12 userspace (`1.15@6133110`) and untouched A15 `gpueb_a`. |
| **Stock 6.12 Base SoC/Board Modules** | `stock_a16/` (merged into `vendor_dlkm_612_v24.img` via `scripts/build_phase1_v24.py`) | Preserves 100% of Transsion `nt37703a` 120Hz AMOLED panel, `tc_*` wired/wireless charging (`sc8950`/`hl7139a`/`mt5728`/`bq27z561`), `tran_fp`, `st21nfc`, `imgsensor_isp6s`, `aw87xxx`, `aw22xxx`, `tran_flashlight`, `richtap_haptic_hv`, and `wlan_drv_gen4m_6855`. |

---

## 2. Automated GitHub Actions OSS 6.12 Build

Workflow file: `.github/workflows/build-kernel-612.yml`

### What the Workflow Does
1. Provisions `ubuntu-24.04` with `clang-19`, `lld-19`, and `llvm-19`.
2. Shallow-fetches AOSP GKI `6.12.38` (`b575a0b6e647`) and sparse-fetches Motorola's MT6855 6.12 headers (`android-16-release-w1vo36.88-36-7`).
3. Applies `phase2/gki_612_stock.config` and `phase2/Module.symvers.stock612`, runs `make modules_prepare` (and optionally builds a gzip-compressed `Image-6.12.38.gz` for patched A15 `lk_a` when `build_gki_image: true`).
4. Compiles and debug-strips `drm_a12_compat.ko`, `mtk-vcodec-dec.ko`, and `mtk-vcodec-enc.ko` with `UBSAN_SANITIZE := n` and `ARCH=arm64 LLVM=1 LLVM_IAS=1`.
5. Runs `phase2/scripts/verify_module_abi.py` to hard-gate every build on:
   - `.gnu.linkonce.this_module` size == **`1600` bytes**
   - **0 missing / 0 mismatched** symbol CRCs against `Module.symvers.stock612`
   - **0 UBSAN `brk #0x55xx` traps**
   - Exact **KCFI typeid hashes** (`venc_encode_prepare = 0xbe31284e`, `venc_encode_unprepare = 0xbe31284e`, `mtk_vcodec_gce_timeout_dump = 0x0ef81b7d`)
6. Publishes all compiled `.ko` modules + `SHA256SUMS.txt` as the `x6851b-linux-6.12-oss-modules` artifact.

### Running Locally in WSL2 Ubuntu 24.04
```bash
# Rebuild mtk-vcodec-dec.ko & mtk-vcodec-enc.ko
bash /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1/build.sh all

# Verify ABI, UBSAN, and KCFI
python3 phase2/scripts/verify_module_abi.py phase2/sources/mtk_vcodec_v1/mtk-vcodec-enc.ko \
  --objdump llvm-objdump-19 \
  --kcfi venc_encode_prepare=be31284e \
  --kcfi venc_encode_unprepare=be31284e \
  --kcfi mtk_vcodec_gce_timeout_dump=0ef81b7d

# Repack and verify dtbo_612_v24.img + EROFS vendor_dlkm_612_v24.img (Windows PowerShell)
python scripts\build_phase1_v24.py
```

---

## 3. Optional Future Full-Tree Kleaf Build (`x6851b-kernel-manifest`)
If you later replace the remaining stock board `.ko` binaries (e.g. `nt37703a`, `tc_*`, `imgsensor_isp6s`) with a 100% from-source Kleaf/Bazel build, combine:
- `MotorolaMobilityLLC/kernel-build-kernel` + `kernel-build-bazel_mgk_rules` (`android-16-release-w1vo36.88-36-7`)
- `MotorolaMobilityLLC/kernel-kernel_device_modules-6.12` (MT6855 SoC drivers)
- `ramabondanp/alps-kernel_device_modules` (`x6871-android16-6.12`) & `transsion-kernel_device_modules-6.1` (Transsion `tc_*`, `nt37703a`, `s5khm6sx`/`gc32e1`/`gc02m3`, `tran_fp`, `richtap_haptic_hv`)
- The in-repo `phase2/sources/` patches (`drm_a12_compat`, `mtk_vcodec_v1`, `gud_510`, `a15_gpufreq`) to preserve XOS 15 A12-vendor compatibility.
