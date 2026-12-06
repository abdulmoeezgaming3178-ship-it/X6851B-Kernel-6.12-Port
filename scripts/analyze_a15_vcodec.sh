#!/bin/bash
A15=/root/vcodec_src/a15_vcodec/drivers/media/platform/mtk-vcodec
A16=/root/gpu_src/mtk_gpu_hdrs/drivers/media/platform/mtk-vcodec

echo "=== 1. Check all #include in A15 mtk-vcodec (non-linux/standard) ==="
grep -rh '^#include' "$A15" | sort -u | grep -vE '<(linux|media|uapi|asm|soc)/'

echo ""
echo "=== 2. Check VCP / SMI / VCU references in A15 mtk-vcodec ==="
grep -rnE 'vcp_|mtk_smi_|is_vcp_ready|get_vcp_generation|trigger_vcp_halt|vcp_ipidev|vcp_support|dvfsrc-vcore|bandwidth-table|max-op-rate|uniq_dom|mt6855-vcodec|vcodec-dec|vcodec-enc' "$A15" | head -n 90

echo ""
echo "=== 3. Check A15 mtk_vcodec_is_vcp & mtk_vcodec_vcp ==="
grep -rn -C 6 'mtk_vcodec_is_vcp\|mtk_vcodec_vcp' "$A15" | head -n 60

echo ""
echo "=== 4. Check A15 v1/mtk_vcodec_dec_pm_plat.c & enc_pm_plat.c DT parsing ==="
grep -rn 'of_property\|regulator_get\|mtk_smi_larb\|pm_runtime\|devm_pm_opp' "$A15/v1/" "$A15/mtk_vcodec_dec_pm.c" "$A15/mtk_vcodec_enc_pm.c" | head -n 80
