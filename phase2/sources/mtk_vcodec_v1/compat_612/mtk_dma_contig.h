/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _COMPAT_MTK_DMA_CONTIG_H_
#define _COMPAT_MTK_DMA_CONTIG_H_
#include <linux/refcount.h>
#include <linux/dma-buf.h>
#include <media/videobuf2-dma-contig.h>
#include <media/videobuf2-memops.h>

/* Exact GKI 6.12.38 struct vb2_dc_buf layout from drivers/media/common/videobuf2/videobuf2-dma-contig.c */
struct vb2_dc_buf {
	struct device			*dev;
	void				*vaddr;
	unsigned long			size;
	void				*cookie;
	dma_addr_t			dma_addr;
	unsigned long			attrs;
	enum dma_data_direction		dma_dir;
	struct sg_table			*dma_sgt;
	struct frame_vector		*vec;

	/* MMAP related */
	struct vb2_vmarea_handler	handler;
	refcount_t			refcount;
	struct sg_table			*sgt_base;

	/* DMABUF related */
	struct dma_buf_attachment	*db_attach;

	struct vb2_buffer		*vb;
	bool				non_coherent_mem;
};

#endif
