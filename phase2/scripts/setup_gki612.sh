#!/usr/bin/env bash
set -euo pipefail

cd /root/gki612

# Ensure clang-19 / lld-19 / llvm-19 are the default LLVM=1 toolchain
for tool in clang ld.lld llvm-ar llvm-nm llvm-strip llvm-objcopy llvm-objdump llvm-readelf llvm-as; do
    ln -sf "/usr/bin/${tool}-19" "/usr/local/bin/${tool}"
done
export PATH="/usr/local/bin:$PATH"

cp /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/analysis/a16_612_config.txt .config
sed -i 's/\r$//' .config

# Match exact stock A16 kernel release + ABI flags (keep CONFIG_DEBUG_INFO_BTF_MODULES=y & CONFIG_MODULE_SIG=y for exact struct module = 0x640!)
scripts/config --set-str CONFIG_LOCALVERSION '-android16-5-gb575a0b6e647-ab14355190-4k'
scripts/config --disable CONFIG_LOCALVERSION_AUTO
scripts/config --disable CONFIG_RUST
scripts/config --disable CONFIG_MODULE_SIG_ALL
scripts/config --disable CONFIG_TRIM_UNUSED_KSYMS

make -j"$(nproc)" ARCH=arm64 LLVM=1 LLVM_IAS=1 olddefconfig

echo "=== Key ABI flags after olddefconfig ==="
grep -E '^(CONFIG_LOCALVERSION|CONFIG_CFI_CLANG|CONFIG_CFI_ICALL_NORMALIZE|CONFIG_SHADOW_CALL_STACK|CONFIG_DYNAMIC_SCS|CONFIG_MODVERSIONS|CONFIG_EXTENDED_MODVERSIONS|CONFIG_DEBUG_INFO_BTF|CONFIG_MEM_ALLOC_PROFILING|CONFIG_MODULE_SIG|CONFIG_LTO|CONFIG_ARM64_PTR_AUTH)=' .config || true

make -j"$(nproc)" ARCH=arm64 LLVM=1 LLVM_IAS=1 modules_prepare

echo "=== include/config/kernel.release ==="
cat include/config/kernel.release

cp /mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/Module.symvers.stock612 Module.symvers
sed -i 's/\r$//' Module.symvers
touch protected_module_names_list
echo "Module.symvers lines: $(wc -l < Module.symvers)"
echo "=== GKI 6.12.38 modules_prepare DONE ==="
