#!/bin/bash
echo "=== Check cameraisp in a15_vcodec and mtk_gpu_hdrs ==="
cd /root/vcodec_src/a15_vcodec && git sparse-checkout add drivers/misc/mediatek/cameraisp 2>&1 | tail -n 5 || true
cd /root/gpu_src/mtk_gpu_hdrs && git sparse-checkout add drivers/misc/mediatek/cameraisp 2>&1 | tail -n 5 || true

echo "--- A15 cameraisp headers ---"
find /root/vcodec_src/a15_vcodec/drivers/misc/mediatek/cameraisp -name '*.h' 2>/dev/null | grep -iE 'isp_6s|dip|wpe|mfb|fdvt|mem' | head -n 30
echo "--- A16 cameraisp headers ---"
find /root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/cameraisp -name '*.h' 2>/dev/null | grep -iE 'isp_6s|dip|wpe|mfb|fdvt|mem' | head -n 30

echo ""
echo "=== Diff A15 vs A16 camera_isp / camera_dip / camera_mem ioctl headers (if present) ==="
for pair in \
  "src/isp_6s/inc/camera_isp.h:src/isp_6s/inc/camera_isp.h" \
  "dpe/isp_6s/camera_dpe.h:dpe/isp_6s/camera_dpe.h" \
  "dip/isp_6s/camera_dip.h:dip/isp_6s/camera_dip.h" \
  "wpe/isp_6s/camera_wpe.h:wpe/isp_6s/camera_wpe.h" \
  "mfb/isp_6s/camera_mfb.h:mfb/isp_6s/camera_mfb.h" \
  "fdvt/5.1/inc/camera_fdvt.h:fdvt/5.1/inc/camera_fdvt.h" \
  "mem/camera_mem.h:mem/camera_mem.h"; do
    a="/root/vcodec_src/a15_vcodec/drivers/misc/mediatek/cameraisp/${pair%%:*}"
    b="/root/gpu_src/mtk_gpu_hdrs/drivers/misc/mediatek/cameraisp/${pair##*:}"
    if [ -f "$a" ] && [ -f "$b" ]; then
        d=$(diff -u "$a" "$b" | grep -E '^[+-]' | grep -vE '^\+\+\+|^---' | wc -l)
        echo "DIFF $pair -> $d changed lines"
        if [ "$d" -gt 0 ] && [ "$d" -lt 80 ]; then
            diff -u "$a" "$b" | grep -E '^[+-]|^@@' | head -n 60
        fi
    fi
done
