#!/usr/bin/env bash
set -euo pipefail
STAGE=/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/builds/phase1_stock612_v14/_work/vendor_dlkm_stage/lib/modules
echo "=== 1. transsion_tranlog.ko deps ==="
grep "transsion_tranlog.ko:" "$STAGE/modules.dep" || true
echo "=== 2. Check bms_battery_monitor+0x180..0x220 in tc_battery.ko ==="
ADDR=$(llvm-nm-19 "$STAGE/tc_battery.ko" | awk '$3=="bms_battery_monitor"{print "0x"$1}')
echo "bms_battery_monitor @ $ADDR"
S=$(printf "0x%x" $((ADDR + 0x160)))
E=$(printf "0x%x" $((ADDR + 0x220)))
llvm-objdump-19 -dr --start-address="$S" --stop-address="$E" "$STAGE/tc_battery.ko"
echo "=== 3. Check ALL power_supply_get_by_name strings in tc_battery.ko ==="
strings "$STAGE/tc_battery.ko" | grep -E "psy|charger|gauge|battery|wired|wireless|bq27|mt6375|tc_" | head -n 40
