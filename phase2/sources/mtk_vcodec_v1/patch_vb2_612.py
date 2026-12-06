#!/usr/bin/env python3
import os, re

V1 = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1"

for rel in ["mtk_vcodec_dec.c", "mtk_vcodec_enc.c", "mtk_vcodec_util.c", "vdec/vdec_vcp_if.c", "venc/venc_vcp_if.c"]:
    p = os.path.join(V1, rel)
    if not os.path.exists(p): continue
    s = open(p).read()
    orig = s
    # Replace q->num_buffers -> vb2_get_num_buffers(q)
    s = re.sub(r'(\b[\w.>-]+)->num_buffers\b', r'vb2_get_num_buffers(\1)', s)
    # Replace q->bufs[idx] -> vb2_get_buffer(q, idx)
    s = re.sub(r'(\b[\w.>-]+)->bufs\[([^\]]+)\]', r'vb2_get_buffer(\1, \2)', s)
    # Replace 5.10 dma_buf_vunmap(dmabuf, buf->vaddr) with 6.12 iosys_map
    s = s.replace(
        'dma_buf_vunmap(buf->db_attach->dmabuf, buf->vaddr);',
        '{ struct iosys_map __map = IOSYS_MAP_INIT_VADDR(buf->vaddr); dma_buf_vunmap_unlocked(buf->db_attach->dmabuf, &__map); }'
    )
    if s != orig:
        open(p, "w").write(s)
        print(f"updated vb2/dmabuf 6.12 APIs in {rel}")
