# Infinix Note 40 Pro+ 5G (X6851B / MT6855) — Linux 6.12.38 Kernel Port for XOS 15

**Status: 100% Hardware Parity Complete (`v25`, Verified on Live Hardware — Zero Known Hardware Limitations!)**
Running **Linux `6.12.38-android15-5-gb575a0b6e647-ab14355190-4k` (GKI 6.12 + KernelSU Next)** on stock **XOS 15 (`X6851B-15.1.2.155`, Android 15 system + Android 12/VNDK 31 vendor)** with untouched encrypted `/data` (no factory reset) and untouched A15 `lk_a`, `tee_a`, `scp_a`, `vcp_a`, `gpueb_a`, `preloader`, and `vbmeta*`.

## Verified Subsystems (`v25`)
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

## Final Flash Partition Set (`v25`)
| Partition | Image |
|---|---|
| `boot_a` | `builds/phase1_stock612_v18/boot_612_v18_ksun.img` |
| `vendor_boot_a` | `builds/phase1_stock612_v17/vendor_boot_612_v17.img` |
| `dtbo_a` | `builds/phase1_stock612_v25/dtbo_612_v25.img` |
| `vendor_dlkm_a` | `builds/phase1_stock612_v24/vendor_dlkm_612_v24.img` |

Flash via `fastbootd` with `scripts/flash_phase1_v25.ps1` (or roll back to stock A15 at any time with `scripts/restore_a15_backup.ps1`).

## Directory Structure
- `.github/workflows/build-kernel-612.yml` — Reproducible GitHub Actions OSS 6.12 build & KMI/UBSAN/KCFI verification pipeline (green CI).
- `phase2/` — Open-source Linux 6.12 kernel module sources (`drm_a12_compat`, `mtk_vcodec_v1`, `gud_510`, `a15_gpufreq`), pinned `gki_612_stock.config`, `Module.symvers.stock612`, and `scripts/verify_module_abi.py`.
- `builds/phase1_stock612_v25/` — Final verified `dtbo_612_v25.img` and `manifest.json` (`v17`/`v18`/`v24` hold the unchanged `vendor_boot_a`/`boot_a`/`vendor_dlkm_a` images).
- `backups/live_a15_slot_a/` — SHA-256 verified backup of all 29 original A15 partitions.
- `scripts/` — Build (`build_phase1_v24.py`, `build_phase1_v25.py`), flash (`flash_phase1_v25.ps1`), 6.12 tuning (`tune_612_x6851b.sh`), rollback (`restore_a15_backup.ps1`), and log-capture utilities.
- `docs/`
  - `01-AUDIT-AND-BACKUPS.md` — Hardware inventory, backup manifest, and firmware comparison.
  - `02-PHASE1-BUILD-AND-BRINGUP-GUIDE.md` — Flashing, `pstore` capture, and rollback guide.
  - `03-A12-VENDOR-VS-612-ABI-ANALYSIS.md` — Complete verified A12-vendor ↔ Linux 6.12 ABI matrix.
  - `04-PHASE2-OSS-612-BLUEPRINT.md` — Open-source Linux 6.12 architecture, pinned donors, and CI build guide.
  - `05-BRINGUP-LOG.md` — Full chronological bring-up log (`v1` through `v25`).
