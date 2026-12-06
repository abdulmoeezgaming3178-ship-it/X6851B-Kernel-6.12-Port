<#
.SYNOPSIS
  Captures full diagnostic logs (dmesg, pstore/ramoops, lsmod, logcat, props) from X6851B.
.DESCRIPTION
  Works both when Android boots to ADB (ro.debuggable=1 / adb root) AND from OrangeFox Recovery
  (to pull /sys/fs/pstore/console-ramoops-0 after a failed boot or panic).
  Writes timestamped run folder under logs/run_<timestamp>/ and generates SUMMARY.txt.
#>
param(
    [string]$Label = "phase1_test"
)

$ErrorActionPreference = 'Continue'
$Base = "C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port"
$Stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$LogDir = Join-Path $Base "logs\run_${Stamp}_${Label}"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

Write-Host "=== Capturing logs into $LogDir ===" -ForegroundColor Cyan

$devs = & adb devices 2>&1 | Out-String
Write-Host $devs
if ($devs -notmatch "\t(device|recovery)") {
    Write-Host "No ADB device/recovery detected!" -ForegroundColor Red
    exit 1
}

# Try adb root (works with adb_debug.prop + force_debuggable)
& adb root 2>&1 | Out-Null
Start-Sleep -Seconds 1

# Determine shell runner (direct root vs su -c)
$idOut = & adb shell "id" 2>&1 | Out-String
$useSu = ($idOut -notmatch "uid=0")
function Run-Adb($cmd, $outFile) {
    $full = if ($useSu) { "su -c '$cmd'" } else { $cmd }
    & adb shell $full 2>&1 | Out-File -Encoding utf8 (Join-Path $LogDir $outFile)
}

Write-Host "-> Capturing kernel version, cmdline, bootconfig, mounts, lsmod..."
Run-Adb "uname -a; cat /proc/version" "uname.txt"
Run-Adb "cat /proc/cmdline" "cmdline.txt"
Run-Adb "cat /proc/bootconfig 2>&1" "bootconfig.txt"
Run-Adb "lsmod" "lsmod.txt"
Run-Adb "mount" "mount.txt"
Run-Adb "getenforce" "selinux.txt"
Run-Adb "getprop" "getprop.txt"
Run-Adb "ps -A" "ps.txt"
Run-Adb "dmesg" "dmesg.txt"
Run-Adb "ls -la /sys/fs/pstore/ 2>&1" "pstore_ls.txt"

Write-Host "-> Pulling /sys/fs/pstore/* (ramoops)..."
$pstoreDir = Join-Path $LogDir "pstore"
New-Item -ItemType Directory -Force -Path $pstoreDir | Out-Null
$pfiles = (& adb shell $(if ($useSu) {"su -c 'ls /sys/fs/pstore 2>/dev/null'"} else {"ls /sys/fs/pstore 2>/dev/null"}) 2>&1) -split "`r?`n" | Where-Object { $_ -and $_ -notmatch "No such" }
foreach ($pf in $pfiles) {
    $pf = $pf.Trim()
    if ($pf) {
        Run-Adb "cat /sys/fs/pstore/$pf" "pstore\$pf"
        Write-Host "   Saved pstore/$pf" -ForegroundColor Green
    }
}

if ($devs -match "\tdevice") {
    Write-Host "-> Capturing logcat (all buffers) and service status..."
    & adb logcat -d -b all 2>&1 | Out-File -Encoding utf8 (Join-Path $LogDir "logcat_all.txt")
    Run-Adb "service list" "service_list.txt"
    Run-Adb "dumpsys SurfaceFlinger 2>&1 | head -n 120" "surfaceflinger.txt"
    Run-Adb "dumpsys battery" "battery.txt"
    Run-Adb "ls -la /dev/dri /dev/pvr* /dev/ged /dev/mali* /dev/mtk* /dev/camera* /dev/snd 2>&1" "dev_nodes.txt"
}

Write-Host "-> Generating SUMMARY.txt..." -ForegroundColor Cyan
$summary = New-Object System.Collections.Generic.List[string]
$summary.Add("=== X6851B BOOT LOG SUMMARY ($Stamp / $Label) ===")
$summary.Add("Kernel: " + ((Get-Content (Join-Path $LogDir "uname.txt") -ErrorAction SilentlyContinue) -join " | "))
$summary.Add("SELinux: " + ((Get-Content (Join-Path $LogDir "selinux.txt") -ErrorAction SilentlyContinue) -join " "))
$modCount = ((Get-Content (Join-Path $LogDir "lsmod.txt") -ErrorAction SilentlyContinue) | Measure-Object -Line).Lines - 1
$summary.Add("Loaded modules (lsmod): $modCount")

$patterns = @(
    "Kernel panic|Unable to handle kernel|Internal error|BUG:|Oops:|Call trace:",
    "PVR|pvrsrvkm|DDK|rgx|gpueb|gpufreq",
    "mediatek_drm|disp|panel|nt37703|hwcomposer|SurfaceFlinger|gralloc",
    "camera|imgsensor|isp6s|vcodec|vcu",
    "snd-soc|mt6855-afe|adsp|audio_ipi|aw87",
    "ccci|md1|wlan|wmt|bt_drv|st21nfc",
    "tc_|charger|battery|bq27|sc8950|hl713|mt5728|focaltech|adaptive",
    "avc:\s*denied|init\.insmod|modprobe|Failed to load|Unknown symbol|disagrees about version"
)

foreach ($file in @("dmesg.txt", "logcat_all.txt", "pstore\console-ramoops-0")) {
    $fp = Join-Path $LogDir $file
    if (Test-Path $fp) {
        $summary.Add("")
        $summary.Add("================ $file ================")
        foreach ($pat in $patterns) {
            $hits = Select-String -Path $fp -Pattern $pat | Select-Object -First 25
            if ($hits) {
                $summary.Add("--- Pattern: $pat ($($hits.Count)+ hits) ---")
                foreach ($h in $hits) { $summary.Add("  L$($h.LineNumber): $($h.Line.Trim())") }
            }
        }
    }
}

$summary | Out-File -Encoding utf8 (Join-Path $LogDir "SUMMARY.txt")
Write-Host "`nDone! Summary written to: $(Join-Path $LogDir 'SUMMARY.txt')" -ForegroundColor Green
