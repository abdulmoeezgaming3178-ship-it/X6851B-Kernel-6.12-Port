#!/bin/bash
echo "=== 1. Check module_mutex around module_notify_list in kernel/module/main.c ==="
grep -n -C 8 'module_notify_list' /root/gki612/kernel/module/main.c
echo ""
echo "=== 2. Check module_mutex usage in kernel/kprobes.c ==="
grep -n -C 5 'module_mutex' /root/gki612/kernel/kprobes.c || echo "No module_mutex in kernel/kprobes.c!"
echo ""
echo "=== 3. Check register_kprobe -> check_kprobe_address_safe in kernel/kprobes.c ==="
grep -n -A 35 'check_kprobe_address_safe(' /root/gki612/kernel/kprobes.c
