# Infinix Note 40 Pro+ 5G (X6851B / MT6855) — Linux 6.12.38 (`Newbies-kernel`) Port for XOS 15

**Status: 100% Hardware Parity + Nov 2026 Security Patch + OrangeFox R12.0-15 Recovery + DSU/GSI Boot Fix (`v27`, Verified on Live Hardware!)**
Running **`6.12.38-android15-5-Newbies-kernel-2026-11-4k`** (Official Google GKI `android16-6.12-2025-09_r40`, Nov 18, 2026 ASB security patches, `KMI_GENERATION=5`, KernelSU Next v3.4.2) + **OrangeFox R12.0-15 Recovery** on stock **XOS 15 (`X6851B-15.1.2.155`, Android 15 system + Android 12/VNDK 31 vendor)** with untouched encrypted `/data` (no factory reset) and untouched A15 `lk_a` (including Fenrir LK spoofing), `tee_a`, `scp_a`, `vcp_a`, `gpueb_a`, `preloader`, and `vbmeta*`.

## Verified Subsystems (`v27`)
- **DSU / Unsigned GSI & Custom ROM Boot Support alongside Fenrir LK (`v27`):** `vendor_boot_612_v27_ofox.img` strips `avb`/`avb=vbmeta_system`/`avb_keys` from `first_stage_ramdisk/fstab.mt6855` (and comments out `vbmeta_system`), adds `erofs` + `ext4` mount pairs for all 14 dynamic partitions (`system`, `system_ext`, `vendor`, `product`, `vendor_dlkm`, `odm_dlkm`, and all `tr_*` + `tr_overlayfs`), keeps Linux 6.12's `112b0000.ufshci` on `/data`, and removes `formattable` from `/mnt/vendor/persist`. Verified live booting both untouched stock XOS 15 and an unsigned Android 17 (API 37) DSU with Fenrir's `green` / `locked` / `flash.locked=1` spoof intact and zero `/data` wipe!
- **Security-Patched GKI 6.12 Kernel (`v26`):** Upgraded from Oct 2025 `b575a0b6e647` → Official Google GKI **`android16-6.12-2025-09_r40`** (`ab16966449`, `gefff946a1b66`, built **Nov 18, 2026**, `100+` ASB kernel CVE patches + ARM64 errata `4118414`/`4193714`, `0` missing / `0` CRC mismatches across all 578 active `.ko` modules + `kernelsu.ko`), renamed to **`Newbies-kernel`** with `boot.img` SPL `2026-11`.
- **OrangeFox R12.0-15 Recovery on Linux 6.12 (`v26`):** Integrated natively in `vendor_boot_612_v26_ofox.img` (`58.66 MiB`, 231 6.12 modules) with 1-instruction ARM64 recovery-mode fix (`mov w9, #0x304 -> #0x300`) in `adaptive-ts.ko` and `richtap_haptic_hv.ko` — verified live with DRM display, backlight, FocalTech touchscreen (`mtk-tpd`), AW86927 haptics, Kinibi TEE FBE `/data` decryption (`/data/media/0`), USB MTP, and ADB!
- **Display & Touch (120Hz AMOLED):** `mediatek_drm_v1` + `nt37703a_fhdp_dsi_vdo_tm_tm_120hz_x6851` + full brightness (`dtbo_612_v25.img`) + `focaltech_ft3683g` + `drm_a12_compat.ko` HRT/atomic/touch bridges.
- **GPU (PowerVR BXM-8-256):** Custom Linux 6.12 DDK `1.15@6133110` (`pvrsrvkm.ko`) + `mtk_gpufreq_wrapper.ko` matching stock A12 userspace.
- **TEE & Encrypted `/data`:** Custom Linux 6.12 Kinibi `510` (`mcDrvModule.ko`) matching untouched A15 `tee_a` (no data wipe).
- **Hardware Video Encode & Decode (MT6855 Split-Codec):**
  - **VDEC:** `mtk-vcodec-dec.ko` on VCP + MDP (`1080p` H.264/HEVC decode, 0 faults).
  - **VENC:** `mtk-vcodec-enc.ko` on VCU (`v3avpud` + 2 GCE threads, 32-bit `dom[1] < 4 GB`, balanced IRQ/clock refcounting) — verified at **83 fps `screenrecord`** and **1080p 30fps Camera recording + AAC audio (0 us drift, 0 kernel warnings)**.
- **100% Peripheral Parity (`v25` Verified on Cold Boot):**
  - **Elliptic Virtual Ultrasound Proximity (`v25`):** `dtbo_612_v25.img` `fragment@91` appends IPI `0x38`/`0x39` after `mbox=3` matching untouched A15 `scp_a.img`'s exact binary layout — live bidirectional AP ↔ SCP roundtrip verified (`engine_version 1000.89.4516.40201`, `/dev/elliptic0..1`, `0` SCP resets!).
  - **Active Halo LED (`aw22xxx_led@6a`, `imax=0x06`), Front/Back/360° Flashlight (`flashlights_tran@64`), USB OTG (`OTG_CTL`), RichTap HD Haptics (`/dev/aw8697_haptic`), Stereo Smart PA (`aw87xxx_pa@58`/`@59`, both ACF calibrated), Boot Keypad (`hw-recovery-key`/`hw-factory-key`), Camera (108MP Rear + 32MP Front), Modem (5G/4G LTE `MOLY.NR15.R3.MP.V211.P10`), Wi-Fi 5GHz, Bluetooth, 35 Sensors/SCP (0 resets), IR Blaster, Fingerprint, NFC & Google Wallet, GPS, FM Radio, Wired & Wireless Charging.**
- **Optional Linux 6.12 Tuning:** `scripts/tune_612_x6851b.sh` (KernelSU Next `service.d` — MGLRU `min_ttl_ms=1000`, `vm.swappiness=60`, `fq_codel` qdisc, UFS/dm `read_ahead_kb=128`, `iostats=0`).

## Final Flash Partition Set (`v27`)
| Partition | Image |
|---|---|
| `boot_a` | `builds/phase1_stock612_v26/boot_612_v26_r40_newbies_ksun.img` |
| `vendor_boot_a` | `builds/phase1_stock612_v27/vendor_boot_612_v27_ofox.img` |
| `dtbo_a` | `builds/phase1_stock612_v25/dtbo_612_v25.img` |
| `vendor_dlkm_a` | `builds/phase1_stock612_v24/vendor_dlkm_612_v24.img` |

Flash via `fastbootd` with `scripts/flash_phase1_v27.ps1` (pass `-AllFour` on fresh install, or omit if upgrading from `v26`; roll back to stock A15 at any time with `scripts/restore_a15_backup.ps1`).

## Directory Structure
- `.github/workflows/build-kernel-612.yml` — Reproducible GitHub Actions OSS 6.12 build & KMI/UBSAN/KCFI verification pipeline (green CI).
- `phase2/` — Open-source Linux 6.12 kernel module sources (`drm_a12_compat`, `mtk_vcodec_v1`, `gud_510`, `a15_gpufreq`), pinned `gki_612_stock.config`, `Module.symvers.stock612`, and `scripts/verify_module_abi.py`.
- `builds/phase1_stock612_v27/` — Latest verified `vendor_boot_612_v27_ofox.img` and `manifest.json` (`v26`/`v25`/`v24` hold the unchanged `boot_a`/`dtbo_a`/`vendor_dlkm_a` images).
- `backups/live_a15_slot_a/` — SHA-256 verified backup of all 29 original A15 partitions.
- `scripts/` — Build (`build_phase1_v24.py`..`build_phase1_v27.py`, `build_vendor_module.py`), flash (`flash_phase1_v27.ps1`), 6.12 tuning (`tune_612_x6851b.sh`), rollback (`restore_a15_backup.ps1`), and log-capture utilities.
- `docs/`
  - `01-AUDIT-AND-BACKUPS.md` — Hardware inventory, backup manifest, and firmware comparison.
  - `02-PHASE1-BUILD-AND-BRINGUP-GUIDE.md` — Flashing, `pstore` capture, and rollback guide.
  - `03-A12-VENDOR-VS-612-ABI-ANALYSIS.md` — Complete verified A12-vendor ↔ Linux 6.12 ABI matrix.
  - `04-PHASE2-OSS-612-BLUEPRINT.md` — Open-source Linux 6.12 architecture, pinned donors, and CI build guide.
  - `05-BRINGUP-LOG.md` — Full chronological bring-up log (`v1` through `v27`).
