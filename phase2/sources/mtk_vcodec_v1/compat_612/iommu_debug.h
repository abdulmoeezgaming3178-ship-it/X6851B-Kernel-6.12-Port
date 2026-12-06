/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _COMPAT_IOMMU_DEBUG_H_
#define _COMPAT_IOMMU_DEBUG_H_

#include <linux/types.h>

typedef int (*mtk_iommu_fault_callback_t)(int port,
	dma_addr_t mva, void *cb_data);

int mtk_iommu_register_fault_callback(int port,
	mtk_iommu_fault_callback_t fn,
	void *cb_data, bool is_vpu);

int mtk_iommu_unregister_fault_callback(int port, bool is_vpu);

#endif
