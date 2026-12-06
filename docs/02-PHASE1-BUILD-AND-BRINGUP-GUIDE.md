# Phase 1: Stock A16 Linux 6.12.38 Bring-Up & Testing Guide (XOS 15)

**Goal of Phase 1:** Boot X6851B's official Android 16 Linux `6.12.38-android16-5` GKI kernel + modules on top of your existing **XOS 15 (`15.1.2.155`, Android 15 system + Android 12 vendor)** with full root ADB and `pstore`/`ramoops` logging, so we can empirically catalog **every single A12-vendor ↔ Linux 6.12 ABI break** before building the open-source 6.12 kernel in Phase 2.

---

## 1. What Was Built (`builds/phase1_stock612_v1/`)

Generated reproducibly by `scripts/build_phase1_v1.py` (using pure-Python binary CPIO `newc` editing to preserve 100% exact POSIX permissions & symlinks on Windows, and MIO-KITCHEN's `magiskboot` + `mkfs.erofs`):

| Artifact | Size | SHA-256 (prefix) | Exact Composition |
|---|---:|---|---|
| `boot_612_v1.img` | 67,108,864 B | `705b40a7514adf95` | Header v4 (`12.0.0` / `2025-09` from stock A15); raw `6.12.38-android16-5` ARM64 `Image` **recompressed to `gzip`** (verified required by A15 `lk_a`); clean stock A15 generic ramdisk (`init` `0750`, no 5.10 `kernelsu.ko`) + `adb_debug.prop` (`ro.debuggable=1`, `ro.force.debuggable=1`, `ro.adb.secure=0`) + `force_debuggable` |
| `vendor_boot_612_v1.img` | 28,991,488 B | `29c196942477913b` | Spec-compliant v4 `vendor_boot` (`dtb_addr=0x47c80000`); stock A16 6.12 `dtb` (216,341 B, includes `android_arch_task_struct_size=512`); stock A15 ramdisk base with `/lib/modules/*` replaced by all **239 A16 6.12 first-stage `.ko`** + metadata; `first_stage_ramdisk/fstab.mt6855` kept on A15 layout with `,avb` stripped from `vendor_dlkm` & `odm_dlkm`; bootconfig (`rcu_nocbs=all`, `enable_rcu_lazy=1`, `rcu_cpu_stall_cputime=1`, `androidboot.selinux=permissive`) |
| `dtbo_612_v1.img` | 8,388,608 B | `0f21959b8f3f9cc0` | Stock A16 `dtbo.img` matching A16 6.12 `dtb` & driver bindings |
| `vendor_dlkm_612_v1.img` | 26,669,056 B | `ee2da02734efb992` | Merged EROFS (`-zlz4hc,9`, blksz 4096, `u:object_r:vendor_file:s0`) combining all **339 unique `.ko`** from A16 `vendor_dlkm` (190) + `odm_dlkm` (71) + `system_dlkm` extras (78), with regenerated `/vendor_dlkm/lib/modules/...` `modules.dep`, combined `modules.load` (242 modules), `modules.alias` (1,678 lines), `modules.softdep`, and A15 `/etc/build.prop` |

### Key Safety Guarantees for Test Boot #1
- **Patched `lk_a` is NOT touched.** (Because A15 `lk_a` only has `gzip` kernel decompression, we explicitly recompressed the 6.12 kernel from `lz4_legacy` → `gzip`.)
- **`vbmeta*`, `system_a`, `vendor_a`, `product_a`, `userdata`, and `preloader` are NOT touched.**
- **Co-processor firmwares (`gpueb`, `sspm`, `scp`, `vcp`, `tee`, `gz`, `md1img`) are NOT touched on Test Boot #1** — we first observe how 6.12 behaves against A15's existing firmwares, and only selectively test updated co-processor blobs if `dmesg`/`pstore` proves an IPC mismatch.
- **`super` has 2.55 GB of free space** (`lpdump` verified 9.45 GB used / 12.88 GB total), so resizing `vendor_dlkm_a` from `14,217,216` B → `26,669,056` B is completely safe and instantly reversible.
- **Note on OrangeFox Recovery during Test Boot #1:** Because recovery lives inside `vendor_boot_a`, flashing `vendor_boot_612_v1.img` temporarily replaces OrangeFox with stock recovery while testing. Bootloader `fastboot` (Vol- + Power / `adb reboot bootloader`) is ALWAYS intact and restores OrangeFox (`backups/live_a15_slot_a/partitions/vendor_boot_a.img`) in ~2 seconds.

---

## 2. Flashing Procedure (When Phone Is Plugged Back In)

### Option A — Automated Script (Recommended)
1. Boot into **fastbootd** (`adb reboot fastboot`, OR in OrangeFox: *Reboot → Fastboot*).
2. Run:
   ```powershell
   powershell -ExecutionPolicy Bypass -File "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\flash_phase1_v1.ps1"
   ```
   The script verifies every SHA-256 checksum, confirms `is-userspace: yes` (`fastbootd`), resizes `vendor_dlkm_a`, flashes the 4 partitions on slot `_a`, and reboots.

### Option B — Manual Commands (in `fastbootd`)
```powershell
cd C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\builds\phase1_stock612_v1
fastboot getvar is-userspace                                    # Must print "yes"
fastboot resize-logical-partition vendor_dlkm_a 26669056
fastboot flash vendor_dlkm_a vendor_dlkm_612_v1.img
fastboot flash boot_a boot_612_v1.img
fastboot flash vendor_boot_a vendor_boot_612_v1.img
fastboot flash dtbo_a dtbo_612_v1.img
fastboot reboot
```

---

## 3. Capturing Boot Logs & Panic Post-Mortems

### Case 1: Phone Reaches ADB (Even If Screen Is Black or Stuck on Bootanimation)
Wait 30–60 seconds after reboot, then run:
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\capture_boot_logs.ps1" -Label "v1_first_boot"
```
This dumps `uname`, `cmdline`, `bootconfig`, `dmesg`, `lsmod`, `mount`, `logcat_all`, `pstore/*`, `service_list`, `SurfaceFlinger`, `/dev/` nodes, and an auto-triaged `SUMMARY.txt` into `logs/run_<timestamp>_v1_first_boot/`.

### Case 2: Early Kernel Panic / Instant Reboot Loop (No Android ADB)
Because `ramoops` (`0x48090000`, 256 KB console buffer) persists across warm resets:
1. Hold **Vol- + Power** to enter bootloader `fastboot` (DO NOT pull power/hard power-off — keep RAM powered so `ramoops` survives!).
2. Flash back ONLY your backed-up 5.10 `boot_a` + OrangeFox `vendor_boot_a` + `dtbo_a` (takes 3 seconds) and boot directly into **OrangeFox Recovery** (NOT Android, or even into Android — `/sys/fs/pstore/console-ramoops-0` is readable in both!):
   ```powershell
   powershell -ExecutionPolicy Bypass -File "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\restore_a15_backup.ps1" -BootOnly -NoAutoReboot
   fastboot reboot recovery
   ```
3. Once OrangeFox ADB appears, IMMEDIATELY capture `pstore`:
   ```powershell
   powershell -ExecutionPolicy Bypass -File "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\capture_boot_logs.ps1" -Label "v1_panic_pstore"
   ```
4. Then finish restoring `vendor_dlkm_a` via `restore_a15_backup.ps1` (in fastbootd) so XOS 15 boots normally again!

---

## 4. Full Rollback to Original XOS 15 State

From bootloader `fastboot` or `fastbootd`:
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\scripts\restore_a15_backup.ps1"
```
This verifies backup checksums, flashes back your original KernelSU `boot_a.img`, OrangeFox `vendor_boot_a.img`, `dtbo_a.img`, resizes `vendor_dlkm_a` back to `14,217,216` bytes, and flashes original `vendor_dlkm_a.img`.
