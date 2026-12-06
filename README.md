# Infinix Note 40 Pro+ 5G (X6851B / MT6855) — Linux 6.12.38 Kernel Port for XOS 15

**Status: Daily-Driver & Peripheral Parity Complete (`v24`, Verified on Live Hardware)**
Running **Linux `6.12.38-android15-5-gb575a0b6e647-ab14355190-4k` (GKI 6.12 + KernelSU Next)** on stock **XOS 15 (`X6851B-15.1.2.155`, Android 15 system + Android 12/VNDK 31 vendor)** with untouched encrypted `/data` (no factory reset) and untouched A15 `lk_a`, `tee_a`, `scp_a`, `vcp_a`, `gpueb_a`, `preloader`, and `vbmeta*`.

## Verified Subsystems (`v24`)
- **Display & Touch (120Hz AMOLED):** `mediatek_drm_v1` + `nt37703a_fhdp_dsi_vdo_tm_tm_120hz_x6851` + full brightness (`dtbo_612_v24.img`) + `focaltech_ft3683g` + `drm_a12_compat.ko` HRT/atomic/touch bridges.
- **GPU (PowerVR BXM-8-256):** Custom Linux 6.12 DDK `1.15@6133110` (`pvrsrvkm.ko`) + `mtk_gpufreq_wrapper.ko` matching stock A12 userspace.
- **TEE & Encrypted `/data`:** Custom Linux 6.12 Kinibi `510` (`mcDrvModule.ko`) matching untouched A15 `tee_a` (no data wipe).
- **Hardware Video Encode & Decode (MT6855 Split-Codec):**
  - **VDEC:** `mtk-vcodec-dec.ko` on VCP + MDP (`1080p` H.264/HEVC decode, 0 faults).
  - **VENC:** `mtk-vcodec-enc.ko` on VCU (`v3avpud` + 2 GCE threads, 32-bit `dom[1] < 4 GB`, balanced IRQ/clock refcounting) — verified at **83 fps `screenrecord`** and **1080p 30fps Camera recording + AAC audio (0 us drift, 0 kernel warnings)**.
- **Peripherals (`v24` Parity Verified on Cold Boot):** Active Halo LED (`aw22xxx_led@6a`, A15 `imax=0x06`, SELinux relabeled cleanly via `drm_a12_compat.ko` with 0 `LedNote` `EACCES`), Front/Back/360° Flashlight (`flashlights_tran@64`), USB OTG (`OTG_CTL` SELinux relabeled, 0 AVCs), RichTap HD Haptics (`/dev/aw8697_haptic` `0666 system:system`), Stereo Smart PA (`aw87xxx_pa@58`/`@59` `dev_index` fixed, both ACF calibrated), Keypad (`hw-recovery-key`/`hw-factory-key` fixed), Camera (108MP Rear + 32MP Front), Modem (5G/4G LTE `MOLY.NR15.R3.MP.V211.P10`), Wi-Fi 5GHz, Bluetooth, Sensors/SCP (0 resets), IR Blaster, Fingerprint, NFC, GPS, FM Radio, Wired & Wireless Charging.
- **Known Limitation:** Elliptic ultrasound proximity (`/dev/elliptic0..1`) remains omitted because A16 `elliptic-ultrasound.ko` targets A16 `scp_a` IPI `56/57` rather than untouched A15 `scp_a` IPI `43/44` (keeping it out guarantees `0` SCP resets).

## Final Flash Partition Set (`v24`)
| Partition | Image |
|---|---|
| `boot_a` | `builds/phase1_stock612_v18/boot_612_v18_ksun.img` |
| `vendor_boot_a` | `builds/phase1_stock612_v17/vendor_boot_612_v17.img` |
| `dtbo_a` | `builds/phase1_stock612_v24/dtbo_612_v24.img` |
| `vendor_dlkm_a` | `builds/phase1_stock612_v24/vendor_dlkm_612_v24.img` |

Flash via `fastbootd` with `scripts/flash_phase1_v24.ps1` (or roll back to stock A15 at any time with `scripts/restore_a15_backup.ps1`).

## Directory Structure
- `.github/workflows/build-kernel-612.yml` — Reproducible GitHub Actions OSS 6.12 build & KMI/UBSAN/KCFI verification pipeline.
- `phase2/` — Open-source Linux 6.12 kernel module sources (`drm_a12_compat`, `mtk_vcodec_v1`, `gud_510`, `a15_gpufreq`), pinned `gki_612_stock.config`, `Module.symvers.stock612`, and `scripts/verify_module_abi.py`.
- `builds/phase1_stock612_v24/` — Final verified `dtbo_612_v24.img`, `vendor_dlkm_612_v24.img`, and `manifest.json` (`v17`/`v18` hold the unchanged `vendor_boot_a`/`boot_a` images).
- `backups/live_a15_slot_a/` — SHA-256 verified backup of all 29 original A15 partitions.
- `scripts/` — Build (`build_phase1_v24.py`), flash (`flash_phase1_v24.ps1`), rollback (`restore_a15_backup.ps1`), and log-capture utilities.
- `docs/`
  - `01-AUDIT-AND-BACKUPS.md` — Hardware inventory, backup manifest, and firmware comparison.
  - `02-PHASE1-BUILD-AND-BRINGUP-GUIDE.md` — Flashing, `pstore` capture, and rollback guide.
  - `03-A12-VENDOR-VS-612-ABI-ANALYSIS.md` — Complete verified A12-vendor ↔ Linux 6.12 ABI matrix.
  - `04-PHASE2-OSS-612-BLUEPRINT.md` — Open-source Linux 6.12 architecture, pinned donors, and CI build guide.
  - `05-BRINGUP-LOG.md` — Full chronological bring-up log (`v1` through `v24`).
