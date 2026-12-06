#!/bin/bash
set -e
DRM="/root/gpu_src/mtk_gpu_hdrs/drivers/gpu/drm/mediatek/mediatek_v2"
echo "=== 1. Check alpha / pixel_blend_mode in mtk_drm_plane.c ==="
grep -n -C 8 "pixel_blend_mode" "$DRM/mtk_drm_plane.c"
echo "=== 2. Check if mtk_crtc_funcs or mtk_plane_funcs pointer equality is checked anywhere ==="
grep -rn "mtk_crtc_funcs\|mtk_plane_funcs" "$DRM/"
echo "=== 3. Check exact A16 struct drm_mtk_layering_info size & offsets via clang ==="
python3 - << 'EOF'
import subprocess
code = r'''
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
typedef uint8_t __u8; typedef uint32_t __u32; typedef uint64_t __u64;
struct mml_frame_info;
struct drm_mtk_layer_config {
    __u32 ovl_id;
    __u32 src_fmt;
    int dataspace;
    __u32 dst_offset_x, dst_offset_y;
    __u32 dst_width, dst_height;
    int ext_sel_layer;
    __u32 src_offset_x, src_offset_y;
    __u32 src_width, src_height;
    __u32 layer_caps;
    __u32 clip;
    __u64 buffer_alloc_id;
    __u8 compress;
    __u8 secure;
};
struct wb_frame_info { __u32 fmt, sw, sh, dw, dh; };
struct dbi_count_info { __u32 en, bh, bv, ss, sn; };
struct drm_mtk_layering_info {
    struct drm_mtk_layer_config *input_config[4];
    int disp_mode[4];
    int disp_mode_idx[4];
    int layer_num[4];
    int gles_head[4];
    int gles_tail[4];
    __u32 disp_caps[4];
    __u32 frame_idx[4];
    int hrt_num;
    __u32 disp_idx;
    __u32 disp_list;
    int res_idx;
    __u32 hrt_weight;
    __u32 hrt_idx;
    struct mml_frame_info *mml_cfg[4];
    struct wb_frame_info wb_cfg[4];
    __u32 exec_reserved_time;
    struct dbi_count_info dbi_count_cfg[4];
};
struct a15_layer_config {
    __u32 ovl_id, src_fmt; int dataspace;
    __u32 dst_offset_x, dst_offset_y, dst_width, dst_height;
    int ext_sel_layer;
    __u32 src_offset_x, src_offset_y, src_width, src_height;
    __u32 layer_caps, clip;
    __u8 compress, secure;
};
struct a15_layering_info {
    struct a15_layer_config *input_config[4];
    int disp_mode[4];
    int disp_mode_idx[4];
    int layer_num[4];
    int gles_head[4];
    int gles_tail[4];
    int hrt_num;
    __u32 disp_idx;
    __u32 disp_list;
    int res_idx;
    __u32 hrt_weight;
    __u32 hrt_idx;
    void *mml_cfg[4];
};
int main(void) {
    printf("A16 layer_config=%zu (compress@%zu secure@%zu)\n",
        sizeof(struct drm_mtk_layer_config),
        offsetof(struct drm_mtk_layer_config, compress),
        offsetof(struct drm_mtk_layer_config, secure));
    printf("A16 layering_info=%zu (hrt_num@0x%zx mml_cfg@0x%zx)\n",
        sizeof(struct drm_mtk_layering_info),
        offsetof(struct drm_mtk_layering_info, hrt_num),
        offsetof(struct drm_mtk_layering_info, mml_cfg));
    printf("A15 layer_config=%zu (compress@%zu secure@%zu)\n",
        sizeof(struct a15_layer_config),
        offsetof(struct a15_layer_config, compress),
        offsetof(struct a15_layer_config, secure));
    printf("A15 layering_info=%zu (hrt_num@0x%zx mml_cfg@0x%zx)\n",
        sizeof(struct a15_layering_info),
        offsetof(struct a15_layering_info, hrt_num),
        offsetof(struct a15_layering_info, mml_cfg));
    return 0;
}
'''
open('/tmp/check_sz.c', 'w').write(code)
subprocess.check_call(['clang-19', '/tmp/check_sz.c', '-o', '/tmp/check_sz'])
print(subprocess.check_output(['/tmp/check_sz']).decode())
EOF
