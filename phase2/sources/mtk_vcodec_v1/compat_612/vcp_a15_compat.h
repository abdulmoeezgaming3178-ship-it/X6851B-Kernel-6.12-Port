/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _VCODEC_V1_COMPAT_612_H_
#define _VCODEC_V1_COMPAT_612_H_

#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/vmalloc.h>
#include <linux/pm_runtime.h>
#include <linux/version.h>
#include <linux/iosys-map.h>
#include <linux/dma-buf.h>
#include <linux/soc/mediatek/mtk_tinysys_ipi.h>
#include "vcp.h"
#include "vcp_status.h"
#include "vcp_feature_define.h"

/* A15 -> A16 VCP IOMMU enum compatibility */
#ifndef VCP_IOMMU_VDEC_512MB1
#define VCP_IOMMU_VDEC_512MB1   VCP_IOMMU_VDEC
#endif
#ifndef VCP_IOMMU_VENC_512MB2
#define VCP_IOMMU_VENC_512MB2   VCP_IOMMU_VENC
#endif
#ifndef VCP_IOMMU_256MB1
#define VCP_IOMMU_256MB1        VCP_IOMMU_VCP
#endif
#ifndef VCP_IOMMU_WORK_256MB2
#define VCP_IOMMU_WORK_256MB2   VCP_IOMMU_WORK
#endif

#ifndef VCP_EVENT_PRE_SUSPEND
#define VCP_EVENT_PRE_SUSPEND   99
#endif

/* A15 -> A16 VCP status API compatibility */
#define vcp_register_feature(id)             vcp_register_feature_ex(id)
#define vcp_deregister_feature(id)           vcp_deregister_feature_ex(id)
#define vcp_get_reserve_mem_phys(id)         vcp_get_reserve_mem_phys_ex(id)
#define vcp_get_reserve_mem_virt(id)         vcp_get_reserve_mem_virt_ex(id)
#define vcp_get_reserve_mem_size(id)         vcp_get_reserve_mem_size_ex(id)
#define vcp_get_io_device(id)                vcp_get_io_device_ex(id)

static inline unsigned int vcodec_v1_get_vcp_gen(enum feature_id fid)
{
	return vcp_cmd_ex(fid, VCP_GET_GEN, "vcodec_v1");
}

static inline void vcodec_v1_trigger_vcp_halt(enum feature_id fid)
{
	vcp_cmd_ex(fid, VCP_SET_HALT, "vcodec_v1");
}

#ifdef VCODEC_V1_IS_ENC
#define is_vcp_ready(core_id)                is_vcp_ready_ex(VENC_FEATURE_ID)
#define vcp_A_register_notify(nb)            vcp_A_register_notify_ex(VENC_FEATURE_ID, nb)
#define vcp_A_unregister_notify(nb)          vcp_A_unregister_notify_ex(VENC_FEATURE_ID, nb)
#define get_vcp_generation()                 vcodec_v1_get_vcp_gen(VENC_FEATURE_ID)
#define trigger_vcp_halt(core_id)            vcodec_v1_trigger_vcp_halt(VENC_FEATURE_ID)
#define VCODEC_V1_VCP_IPIDEV()               vcp_get_ipidev(VENC_FEATURE_ID)
#else
#define is_vcp_ready(core_id)                is_vcp_ready_ex(VDEC_FEATURE_ID)
#define vcp_A_register_notify(nb)            vcp_A_register_notify_ex(VDEC_FEATURE_ID, nb)
#define vcp_A_unregister_notify(nb)          vcp_A_unregister_notify_ex(VDEC_FEATURE_ID, nb)
#define get_vcp_generation()                 vcodec_v1_get_vcp_gen(VDEC_FEATURE_ID)
#define trigger_vcp_halt(core_id)            vcodec_v1_trigger_vcp_halt(VDEC_FEATURE_ID)
#define VCODEC_V1_VCP_IPIDEV()               vcp_get_ipidev(VDEC_FEATURE_ID)
#endif

/* vcp_support in A15 was an int indicating VCP is enabled */
#define vcp_support                          (VCODEC_V1_VCP_IPIDEV() != NULL)

/* SMI larb PM in 6.12 uses runtime PM directly via device links */
static inline int mtk_smi_larb_get(struct device *larbdev)
{
	return pm_runtime_resume_and_get(larbdev);
}

static inline void mtk_smi_larb_put(struct device *larbdev)
{
	pm_runtime_put_sync(larbdev);
}

/* M4U port helpers */
#ifndef MTK_M4U_ID
#define MTK_M4U_ID(larb, port)               ((((larb) & 0x1f) << 5) | ((port) & 0x1f))
#endif
#ifndef MTK_M4U_TO_LARB
#define MTK_M4U_TO_LARB(id)                  (((id) >> 5) & 0x1f)
#endif
#ifndef MTK_M4U_TO_PORT
#define MTK_M4U_TO_PORT(id)                  ((id) & 0x1f)
#endif

/* 5.10 -> 6.12 strlcpy & V4L2 macro renames */
#ifndef strlcpy
#define strlcpy                              strscpy
#endif
#ifndef V4L2_CTRL_CLASS_MPEG
#define V4L2_CTRL_CLASS_MPEG                 0x00990000
#endif

/* Exported MTK vendor symbols from Module.symvers.stock612 */
extern int is_disable_map_sec(void);
extern void mtk_emidbg_dump(void);
extern int mtk_smi_dbg_hang_detect(const char *user);
extern int smi_sysram_enable(struct device *larbdev, const u32 master_id,
			     const bool enable, const char *user);

#endif /* _VCODEC_V1_COMPAT_612_H_ */
