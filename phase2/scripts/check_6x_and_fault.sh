#!/bin/bash
set -e
echo "=== 1. Check ALL KERNEL_VERSION(6, ...) in m25.1 services/server/env/linux/ ==="
for f in $(grep -rl "KERNEL_VERSION(6," /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/services/server/env/linux/ /root/gpu_src/m612_ref/gpu_rgx/m25.1RTM6715691/kernel/drivers/staging/imgtec/kernel_compatibility.h); do
  echo ">>> $f <<<"
  grep -n -C 5 "KERNEL_VERSION(6," "$f"
done
echo "=== 2. Check SEGV_MAPERR in gki612/arch/arm64/mm/fault.c ==="
grep -n -C 15 "SEGV_MAPERR\|VM_FAULT_SIGSEGV\|VM_FAULT_SIGBUS" /root/gki612/arch/arm64/mm/fault.c /root/gki612/mm/memory.c | head -n 80
