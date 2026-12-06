# Infinix Note 40 Pro+ 5G (X6851B / MT6855) — Linux 6.12 Porting Audit & Backup Log

**Date:** 2026-12-05  
**Workspace:** `C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port`  
**Target Device:** Infinix Note 40 Pro+ 5G (`Infinix_X6851B`, `X6851B-OP`, SoC `mt6855` / Dimensity 7020)  
**Active Slot:** `_a`  
**Root / Recovery:** KernelSU (`u:r:ksu:s0`), OrangeFox R12.0 (`vendor_boot_a`), Patched LK (`lk_a`/`lk_b` bootloader spoof)

---

## 1. Safety Backups Created

All live partitions and runtime telemetry were dumped read-only via `adb exec-out` with verified SHA-256 checksums into:

`backups/live_a15_slot_a/`

- **29 Partition Images (`partitions/`):**
  - Boot chain (both slots): `boot_a`, `boot_b`, `vendor_boot_a`, `vendor_boot_b`, `init_boot_a`, `init_boot_b`, `dtbo_a`, `dtbo_b`
  - AVB / Bootloader (both slots): `vbmeta_a/b`, `vbmeta_system_a/b`, `vbmeta_vendor_a/b`, `lk_a`, `lk_b` *(includes user's patched LK)*
  - MediaTek Co-processor Firmware (`_a`): `scp_a`, `sspm_a`, `mcupm_a`, `gpueb_a`, `gz_a`, `dpm_a`, `vcp_a`, `spmfw_a`, `tee_a`, `pi_img_a`, `tkv_a`
  - Dynamic Module Partitions (`_a`): `vendor_dlkm_a`, `odm_dlkm_a`
- **Checksums & Manifest:** `SHA256SUMS.txt`, `backup_manifest.json`
- **Runtime Diagnostics (`device_info/`):**
  - `config.gz` (`/proc/config.gz`), `live_fdt.dtb` (`/sys/firmware/fdt`)
  - `uname.txt`, `cmdline.txt`, `bootconfig.txt`, `getprop.txt`, `lsmod.txt`, `mount.txt`, `lpdump.txt`, `dmesg_boot.txt`
  - `fstab_vendor.txt`, `vendor_egl_libs.txt`, `vendor_modules_list.txt`, `modules_load_order.txt`, `selinux_info.txt`, `hardware_sysfs.txt`

### Emergency Restore Commands (from OrangeFox / Fastboot)
```bash
fastboot flash boot_a backups/live_a15_slot_a/partitions/boot_a.img
fastboot flash vendor_boot_a backups/live_a15_slot_a/partitions/vendor_boot_a.img
fastboot flash dtbo_a backups/live_a15_slot_a/partitions/dtbo_a.img
fastboot flash lk_a backups/live_a15_slot_a/partitions/lk_a.img
# If vendor_dlkm_a / odm_dlkm_a were modified (via fastbootd):
fastboot flash vendor_dlkm_a backups/live_a15_slot_a/partitions/vendor_dlkm_a.img
fastboot flash odm_dlkm_a backups/live_a15_slot_a/partitions/odm_dlkm_a.img
```
> **Note on `pstore` / `ramoops`:** Confirmed **enabled and active** on this device (`ramoops.mem_address=0x48090000`, `ramoops.mem_size=0xe0000`, `/sys/fs/pstore/console-ramoops-0` = 256 KB). Kernel panic traces can be retrieved cleanly from OrangeFox Recovery after any failed test boot.

---

## 2. Firmware Comparison: Running XOS 15 vs Official XOS 16

| Component | XOS 15 (`X6851B-15.1.2.155`, Running) | XOS 16 (`X6851B-16.3.0.130SP09`, A16 Link) |
|---|---|---|
| **System / Framework** | Android 15 (API 35, `AP3A`) | Android 16 (API 36, `BP2A`) |
| **Vendor Base** | **Android 12 (API 31, VNDK 31)**, 64+32-bit | **Android 16 (API 36)**, 64-bit only (`mgvi_64_64only`) |
| **Kernel** | `5.10.237-android12-9` (GKI 5.10, clang 12.0.5) | `6.12.38-android16-5` (GKI 6.12 KMI 5, clang 19.0.1) |
| **`boot.img` Format** | v4, `gzip` kernel (19.6 MB), `lz4_legacy` ramdisk (1.38 MB) | v4, `lz4_legacy` kernel (18.9 MB), **ramdisk = 0 bytes** |
| **`vendor_boot.img`** | v4, 28.4 MB raw ramdisk (230 `.ko`), DTB 233 KB | v4, 33.3 MB raw ramdisk (239 `.ko` + `init`), DTB 216 KB |
| **`vendor_dlkm`** | EROFS 14.2 MB (200 `.ko`) | EROFS 15.1 MB (190 `.ko`) |
| **`odm_dlkm`** | EXT4 348 KB (0 `.ko`) | EROFS 4.5 MB (71 `.ko` — Transsion ODM modules) |
| **`system_dlkm`** | **Not present in `super`** | EROFS 8.0 MB (81 `.ko` — GKI 6.12 modules) |
| **`odm` Partition** | Not present | Present (812 MB zst) |
| **Total Unique `.ko`** | 392 modules | 517 modules (313 shared names, 204 new, 79 removed) |
| **GPU (`pvrsrvkm`)** | PowerVR BXM-8-256, **DDK `1.15@6133110`** (`pvrsrvkm_mt6855.ko`) | PowerVR BXM-8-256, **DDK `25.1@6715691`** (`pvrsrvkm.ko`) |
| **Display Driver** | `mediatek-drm.ko` (panel `nt37703a,fhdp,dsi,vdo,tm,tm,x6851`) | `mediatek_drm_v1.ko` (same panel `nt37703a`) |
| **Charging Stack** | `mtk_charger_framework`, `sc8950`, `hl7138/39`, `mt5728`, `bq27z561` | Transsion unified `tc_*` (`tc_pd_algo`, `tc_pep50`, `tc_sc8950`, `tran_wireless_manager`) |
| **Firmware Partitions** | A15 blobs (`gpueb` 630K, `sspm` 872K, `tee` 815K, `lk` 2.58M) | Updated A16 blobs (`gpueb` 389K, `sspm` 172K, `tee` 1.11M, `lk` 3.02M) |

---

## 3. Verified X6851B Hardware Profile (from live sysfs & stock DTBs)

- **SoC:** MediaTek MT6855 (Dimensity 7020), UFS storage (`112b0000.ufshci`), Hynix `H9QT1GGBN6X129`
- **GPU:** Imagination PowerVR BXM-8-256 (`mediatek,rgx`)
- **Display Panel:** Tianma AMOLED `nt37703a,fhdp,dsi,vdo,tm,tm,x6851`
- **Touchscreen:** FocalTech `focaltech_ft3683g` + Goodix `gt9896s` via `adaptive-ts`
- **Fingerprint:** Optical Goodix (`mediatek,goodix-fp` / `tran_fp` / `gf_fingerprint.default.so`)
- **Cameras (ISP6s):** Main `s5khm6sx` (108MP), Front `gc32e1` (32MP), Aux `gc02m3` (2MP), Flash `aw36515`
- **Audio:** PMIC Codec `mt6369` + Awinic smart PA `aw87xxx_main` + `elliptic_ultrasound` + `adsp`
- **Charging & Power:** `mt6375` PMIC/TCPC, `sc8950`, `hl7138`/`hl7139a`, `mt5728` wireless charging, `bq27z561` TI fuel gauge
- **Haptics / NFC / IR:** Richtap/Awinic `richtap_haptic_hv` (`i2c-11 @ 0x5a`), ST `st21nfc`, `mtk_irtx_pwm`
- **Connectivity:** MediaTek CONNAC1x (`wmt_drv`, `wlan_drv_gen4m_6855`, `bt_drv_connac1x`, `gps_drv_stp`, `fmradio_drv_mt6631_6635`), Modem `ccci_md_all`

---

## 4. Open-Source 6.12 Donor Landscape (Major Good News!)

Unlike `ramabondanp`'s X6871 (MT6895) where SoC support had to be pieced together heavily, **Motorola's official Android 16 Linux 6.12 release ALREADY includes native `mt6855` support**:

1. **`MotorolaMobilityLLC/kernel-kernel_device_modules-6.12`** (`android-16-release-w1vo36.88-36-7`)
   - Contains full `mt6855` clock drivers (`clk-mt6855*.c`, `clkchk-mt6855.c`, `mtk-pd-chk-mt6855.c`) and `mt6855` DTS (`mt6855.dts`, `k6855v1_64.dts`, `mt6855-taipei-*`, `mt6855-bogota-*`).
2. **`MotorolaMobilityLLC/vendor-mediatek-kernel_modules-gpu`** (`android-16-release-w1vo36.88-36-7`)
   - Contains **`mt6855/m25.1RTM6715691`** — the **exact same PowerVR DDK build (`25.1@6715691`)** used in X6851B A16!
   - Also contains **`gpu_rgx/m1.15ED6070602`** (close to X6851B A15's `1.15@6133110` DDK!).
3. **`MotorolaMobilityLLC/vendor-mediatek-kernel_modules-mtkcam`** & **`connectivity-*`** (`android-16-release-w1vo36.88-36-7`)
4. **`MotorolaMobilityLLC/kernel-build-kernel`** & **`kernel-build-bazel_mgk_rules`** (Kleaf/MGK Bazel build rules for 6.12)
5. **`ramabondanp/transsion-kernel_device_modules-6.1`** (Transsion 6.1 OSS drop from `opensource.dev.infinixmobility.com`)
6. **`ramabondanp/x6871-kernel-manifest`** (Proven Kleaf build, repack, and single-boot / 5-image workflow for Infinix 6.12)

---

## 5. Key Engineering Blockers for Running Linux 6.12 on XOS 15

Running 6.12 on **XOS 15** has a major extra hurdle compared to `ramabondanp`'s X6871 (which ran 6.12 on XOS 16, where vendor userspace was ALREADY built for 6.12):

1. **PowerVR GPU DDK Hard Mismatch (`1.15@6133110` vs `25.1@6715691`):**
   - XOS 15's `/vendor` is Android 12 (API 31) with PowerVR userspace DDK `1.15@6133110`.
   - Stock A16 6.12 `pvrsrvkm.ko` is DDK `25.1@6715691` — incompatible with A15's userspace (`DDK_VERSION_MISMATCH`).
2. **A12 Vendor HAL ↔ 6.12 Kernel ABI Differences:**
   - Display (`mediatek-drm` vs `mediatek_drm_v1` with A12 `hwcomposer.mtk_common.so`)
   - Camera ISP6s (`camera.provider@2.6`), Video Codec (`mtk_vcu`/`vcodec`), Audio HAL 7.0 (`adsp`/`audio_ipi`), Modem (`ccci_md_all` + `md1img`), Co-processor firmware IPC (`scp`, `sspm`, `gpueb`, `vcp`, `tee`)
3. **Bootloader (`lk_a`) & Partition Layout Differences:**
   - Current A15 `lk_a` uses `gzip` kernel + ramdisk inside `boot.img` (no `lz4` kernel decompression string found in `lk_a`, no `init_boot` support).
   - Current `super` has no `system_dlkm_a` partition and A15's `fstab` does not mount `system_dlkm` (6.12 GKI modules must either be packed into `vendor_boot`/`vendor_dlkm` or `super` + `fstab` adapted).
4. **Local Build Environment Constraints (for compiling 6.12 from source):**
   - Host is Windows with **53.2 GB free on `C:\`** and **no WSL2 Linux distribution installed yet**.
   - Compiling Android GKI 6.12 + Kleaf/MGK + 450+ `.ko` modules requires Linux x86_64 (WSL2 Ubuntu or a remote Linux/CI build host) and ~45–60 GB disk space (less if using shallow clones or GitHub Actions).
