// SPDX-License-Identifier: GPL-2.0
/*
 * drm_a12_compat.ko — Android 12 (MTK 5.10) hwcomposer.mtk_common.so ABI compatibility
 * bridge for Linux 6.12 mediatek_drm_v1.ko on Infinix Note 40 Pro+ 5G (X6851B / MT6855).
 *
 * Bridges two userspace ABI breaks between stock A15 (5.10) mediatek-drm.ko and
 * stock A16 (6.12) mediatek_drm_v1.ko without modifying stock mediatek_drm_v1.ko
 * (preserving 100% of Transsion panel, AOD, CWB, FOD, and 120Hz AMOLED hooks):
 *
 *  1. DRM_IOCTL_MTK_LAYERING_RULE (0x45):
 *     - A12 hwcomposer sends 168-byte struct drm_mtk_layering_info (hrt_num@0x70,
 *       mml_cfg@0x88) and 60-byte struct drm_mtk_layer_config (no buffer_alloc_id).
 *     - A16 mediatek_drm_v1.ko expects 384-byte struct drm_mtk_layering_info
 *       (disp_caps@0x70, frame_idx@0x80, hrt_num@0x90, mml_cfg@0xa8) and 72-byte
 *       struct drm_mtk_layer_config (with __u64 buffer_alloc_id@0x38), plus
 *       unconditionally copies 360-byte struct mml_frame_info per layer from user.
 *     - We wrap ioctl 0x45, translate A15 <-> A16 structs using a per-mm anonymous
 *       userspace scratch buffer (allocated via vm_mmap), and invoke the real A16
 *       mtk_layering_rule_ioctl so HRT / OVL / lyeblob_ids work natively.
 *
 *  2. Removed A15 atomic DRM properties required by A12 hwcomposer [DRMDEV]:
 *     - CRTC property:  "SKIP_CONFIG" (0 .. 0xFFFFFFFF, default 0)
 *     - Plane property: "PLANE_PROP_PLANE_ALPHA" (0 .. 0xFF, default 0xFF)
 *     - Plane property: "PLANE_PROP_ALPHA_CON" (0 .. 1, default 1)
 *     - We attach these properties to card0's CRTCs/planes and wrap crtc->funcs &
 *       plane->funcs atomic_{set,get}_property so PLANE_ALPHA/ALPHA_CON map directly
 *       to A16's standard DRM state->alpha (16-bit) and state->pixel_blend_mode.
 */

#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/init.h>
#include <linux/slab.h>
#include <linux/mutex.h>
#include <linux/delay.h>
#include <linux/uaccess.h>
#include <linux/mman.h>
#include <linux/mm.h>
#include <linux/kprobes.h>
#include <linux/platform_device.h>
#include <linux/device.h>
#include <linux/string.h>
#include <linux/utsname.h>
#include <linux/workqueue.h>
#include <linux/fs.h>
#include <linux/mount.h>
#include <linux/namei.h>
#include <linux/xattr.h>
#include <linux/wait.h>
#include <linux/sched.h>
#include <linux/ptrace.h>
#include <linux/notifier.h>

#include <drm/drm_drv.h>
#include <drm/drm_device.h>
#include <drm/drm_file.h>
#include <drm/drm_ioctl.h>
#include <drm/drm_crtc.h>
#include <drm/drm_plane.h>
#include <drm/drm_property.h>
#include <drm/drm_mode_object.h>
#include <drm/drm_blend.h>

#define LYE_CRTC 4
#define DRM_MTK_LAYERING_RULE_NR 0x45
#define MAX_LAYERS_PER_CALL 64
#define A16_MML_FRAME_INFO_SIZE 360
#define A15_MML_FRAME_INFO_SIZE 288
#define SCRATCH_VMA_SIZE (32 * 1024) /* 32 KB >= 64 * (72 + 360) = 27,648 B */

/* Binary-verified A15 (5.10) struct drm_mtk_layer_config: 60 bytes */
struct a15_drm_mtk_layer_config {
	u32 ovl_id;
	u32 src_fmt;
	s32 dataspace;
	u32 dst_offset_x, dst_offset_y;
	u32 dst_width, dst_height;
	s32 ext_sel_layer;
	u32 src_offset_x, src_offset_y;
	u32 src_width, src_height;
	u32 layer_caps;
	u32 clip;
	u8  compress;
	u8  secure;
	u8  pad[2];
};

/* Binary-verified A16 (6.12) struct drm_mtk_layer_config: 72 bytes */
struct a16_drm_mtk_layer_config {
	u32 ovl_id;
	u32 src_fmt;
	s32 dataspace;
	u32 dst_offset_x, dst_offset_y;
	u32 dst_width, dst_height;
	s32 ext_sel_layer;
	u32 src_offset_x, src_offset_y;
	u32 src_width, src_height;
	u32 layer_caps;
	u32 clip;
	u64 buffer_alloc_id;
	u8  compress;
	u8  secure;
	u8  pad[6];
};

/* Binary-verified A15 (5.10) struct drm_mtk_layering_info: 168 bytes (0xa8) */
struct a15_drm_mtk_layering_info {
	struct a15_drm_mtk_layer_config __user *input_config[LYE_CRTC]; /* 0x00 */
	s32 disp_mode[LYE_CRTC];                                         /* 0x20 */
	s32 disp_mode_idx[LYE_CRTC];                                     /* 0x30 */
	s32 layer_num[LYE_CRTC];                                         /* 0x40 */
	s32 gles_head[LYE_CRTC];                                         /* 0x50 */
	s32 gles_tail[LYE_CRTC];                                         /* 0x60 */
	s32 hrt_num;                                                     /* 0x70 */
	u32 disp_idx;                                                    /* 0x74 */
	u32 disp_list;                                                   /* 0x78 */
	s32 res_idx;                                                     /* 0x7c */
	u32 hrt_weight;                                                  /* 0x80 */
	u32 hrt_idx;                                                     /* 0x84 */
	void __user *mml_cfg[LYE_CRTC];                                  /* 0x88 */
};

/* Binary-verified A16 (6.12) struct drm_mtk_layering_info: 384 bytes (0x180) */
struct a16_drm_mtk_layering_info {
	struct a16_drm_mtk_layer_config __user *input_config[LYE_CRTC]; /* 0x00 */
	s32 disp_mode[LYE_CRTC];                                         /* 0x20 */
	s32 disp_mode_idx[LYE_CRTC];                                     /* 0x30 */
	s32 layer_num[LYE_CRTC];                                         /* 0x40 */
	s32 gles_head[LYE_CRTC];                                         /* 0x50 */
	s32 gles_tail[LYE_CRTC];                                         /* 0x60 */
	u32 disp_caps[LYE_CRTC];                                         /* 0x70 */
	u32 frame_idx[LYE_CRTC];                                         /* 0x80 */
	s32 hrt_num;                                                     /* 0x90 */
	u32 disp_idx;                                                    /* 0x94 */
	u32 disp_list;                                                   /* 0x98 */
	s32 res_idx;                                                     /* 0x9c */
	u32 hrt_weight;                                                  /* 0xa0 */
	u32 hrt_idx;                                                     /* 0xa4 */
	void __user *mml_cfg[LYE_CRTC];                                  /* 0xa8 */
	u8  tail_pad[384 - 0xc8];                                        /* 0xc8..0x17f */
};

static_assert(sizeof(struct a15_drm_mtk_layer_config) == 60);
static_assert(sizeof(struct a16_drm_mtk_layer_config) == 72);
static_assert(sizeof(struct a15_drm_mtk_layering_info) == 168);
static_assert(sizeof(struct a16_drm_mtk_layering_info) == 384);
static_assert(offsetof(struct a15_drm_mtk_layering_info, hrt_num) == 0x70);
static_assert(offsetof(struct a15_drm_mtk_layering_info, mml_cfg) == 0x88);
static_assert(offsetof(struct a16_drm_mtk_layering_info, hrt_num) == 0x90);
static_assert(offsetof(struct a16_drm_mtk_layering_info, mml_cfg) == 0xa8);

typedef unsigned long (*vm_mmap_fn_t)(struct file *, unsigned long,
				      unsigned long, unsigned long,
				      unsigned long, unsigned long);

static vm_mmap_fn_t g_vm_mmap;
static drm_ioctl_t *g_orig_layering_ioctl;

static struct drm_driver g_compat_driver;
static struct drm_ioctl_desc *g_compat_ioctls;

static struct drm_crtc_funcs g_compat_crtc_funcs;
static int (*g_orig_crtc_set_prop)(struct drm_crtc *, struct drm_crtc_state *,
				   struct drm_property *, uint64_t);
static int (*g_orig_crtc_get_prop)(struct drm_crtc *,
				   const struct drm_crtc_state *,
				   struct drm_property *, uint64_t *);

static struct drm_plane_funcs g_compat_plane_funcs;
static int (*g_orig_plane_set_prop)(struct drm_plane *,
				    struct drm_plane_state *,
				    struct drm_property *, uint64_t);
static int (*g_orig_plane_get_prop)(struct drm_plane *,
				    const struct drm_plane_state *,
				    struct drm_property *, uint64_t *);

static struct drm_property *g_prop_skip_config;
static struct drm_property *g_prop_plane_alpha;
static struct drm_property *g_prop_alpha_con;

/* World-readable (0444) live telemetry under /sys/module/drm_a12_compat/parameters/ */
static unsigned int hrt_calls;
static unsigned int hrt_ok;
static unsigned int hrt_neg_hrt;
static unsigned int hrt_err;
static int last_in_ln0;
static int last_in_dm0;
static int last_in_ghead0;
static int last_in_gtail0;
static int last_out_hrt;
static int last_out_ghead0;
static int last_out_gtail0;
static unsigned int last_out_hrt_idx;
static unsigned int last_out_ovl0;

/* hf_manager A12->A16 ioctl bridge telemetry (0444) */
static int hf_hooked;
static unsigned int hf_calls;
static unsigned int hf_xlated;
static unsigned int hf_last_cmd;

/* Read-only CCCI modem boot_data telemetry + md_type_at_lk fix (0444) */
static int ccci_hooked;
static int ccci_md_type = -999;
static int ccci_orig_md_type = -1;
static int ccci_hdr_md_type = -1;
static int ccci_fixed_md_type;
static unsigned int ccci_boot_calls;
static unsigned int ccci_boot_d0;
static unsigned int ccci_boot_d4;
static unsigned int ccci_boot_d11;
static char ccci_boot_rat[32] = "none";

/* VCU 88B->72B ioctl bridge telemetry (0444) */
static int vcu_hooked;
static unsigned int vcu_calls;
static unsigned int vcu_xlated;

/* TNEK 1000B read compat telemetry (0444) */
static int tnek_hooked;
static unsigned int tnek_opens;
static unsigned int tnek_reads;

/* Elliptic cleanup(0) fix telemetry (0444) */
static int elliptic_fixed;
static unsigned int elliptic_skip_unlocks;

/* Camera cam_mem_ioctl 88B<->104B bridge telemetry (0444) */
static int cam_mem_hooked;
static unsigned int cam_mem_opens;
static unsigned int cam_mem_calls;
static unsigned int cam_mem_xlated;

/* Sensorhub timesync 56B->24B SCP crash fix telemetry (0444) */
static int ts_hooked;
static unsigned int ts_calls;
static unsigned int ts_fixed;

module_param(hrt_calls, uint, 0444);
module_param(hrt_ok, uint, 0444);
module_param(hrt_neg_hrt, uint, 0444);
module_param(hrt_err, uint, 0444);
module_param(last_in_ln0, int, 0444);
module_param(last_in_dm0, int, 0444);
module_param(last_in_ghead0, int, 0444);
module_param(last_in_gtail0, int, 0444);
module_param(last_out_hrt, int, 0444);
module_param(last_out_ghead0, int, 0444);
module_param(last_out_gtail0, int, 0444);
module_param(last_out_hrt_idx, uint, 0444);
module_param(last_out_ovl0, uint, 0444);
module_param(hf_hooked, int, 0444);
module_param(hf_calls, uint, 0444);
module_param(hf_xlated, uint, 0444);
module_param(hf_last_cmd, uint, 0444);
module_param(ccci_hooked, int, 0444);
module_param(ccci_md_type, int, 0444);
module_param(ccci_orig_md_type, int, 0444);
module_param(ccci_hdr_md_type, int, 0444);
module_param(ccci_fixed_md_type, int, 0444);
module_param(ccci_boot_calls, uint, 0444);
module_param(ccci_boot_d0, uint, 0444);
module_param(ccci_boot_d4, uint, 0444);
module_param(ccci_boot_d11, uint, 0444);
module_param_string(ccci_boot_rat, ccci_boot_rat, sizeof(ccci_boot_rat), 0444);
module_param(vcu_hooked, int, 0444);
module_param(vcu_calls, uint, 0444);
module_param(vcu_xlated, uint, 0444);
module_param(tnek_hooked, int, 0444);
module_param(tnek_opens, uint, 0444);
module_param(tnek_reads, uint, 0444);
module_param(elliptic_fixed, int, 0444);
module_param(elliptic_skip_unlocks, uint, 0444);
module_param(cam_mem_hooked, int, 0444);
module_param(cam_mem_opens, uint, 0444);
module_param(cam_mem_calls, uint, 0444);
module_param(cam_mem_xlated, uint, 0444);
module_param(ts_hooked, int, 0444);
module_param(ts_calls, uint, 0444);
module_param(ts_fixed, uint, 0444);

static DEFINE_MUTEX(g_hrt_lock);

/* Scratch buffers guarded by g_hrt_lock */
static struct a15_drm_mtk_layer_config g_k15[MAX_LAYERS_PER_CALL];
static struct a16_drm_mtk_layer_config g_k16[MAX_LAYERS_PER_CALL];
static u8 g_kmml[MAX_LAYERS_PER_CALL * A16_MML_FRAME_INFO_SIZE];

/* Per-mm userspace scratch VMA cache (auto-reclaimed when process exits) */
#define MM_CACHE_SLOTS 8
struct mm_scratch_slot {
	struct mm_struct *mm;
	pid_t tgid;
	unsigned long u_addr;
};
static struct mm_scratch_slot g_mm_cache[MM_CACHE_SLOTS];
static int g_mm_cache_next;

static noinline __nocfi unsigned long call_vm_mmap(unsigned long len)
{
	return g_vm_mmap(NULL, 0, len,
			 PROT_READ | PROT_WRITE,
			 MAP_PRIVATE | MAP_ANONYMOUS, 0);
}

static unsigned long get_user_scratch(void)
{
	struct mm_struct *mm = current->mm;
	pid_t tgid = current->tgid;
	unsigned long addr;
	int i;

	if (!mm || !g_vm_mmap)
		return (unsigned long)-EFAULT;

	for (i = 0; i < MM_CACHE_SLOTS; i++) {
		if (g_mm_cache[i].mm == mm && g_mm_cache[i].tgid == tgid &&
		    g_mm_cache[i].u_addr)
			return g_mm_cache[i].u_addr;
	}

	addr = call_vm_mmap(SCRATCH_VMA_SIZE);
	if (IS_ERR_VALUE(addr)) {
		pr_err("drm_a12_compat: vm_mmap failed (%ld)\n", (long)addr);
		return addr;
	}

	i = g_mm_cache_next;
	g_mm_cache_next = (g_mm_cache_next + 1) % MM_CACHE_SLOTS;
	g_mm_cache[i].mm = mm;
	g_mm_cache[i].tgid = tgid;
	g_mm_cache[i].u_addr = addr;

	pr_info("drm_a12_compat: allocated %uB scratch VMA @ 0x%lx for pid %d (%s)\n",
		SCRATCH_VMA_SIZE, addr, tgid, current->comm);
	return addr;
}

static int a12_mtk_layering_rule_ioctl(struct drm_device *dev, void *data,
				       struct drm_file *file_priv)
{
	struct a15_drm_mtk_layering_info a15;
	struct a16_drm_mtk_layering_info a16;
	unsigned long u_scratch, u_cur;
	int d, j, base = 0, total_layers = 0;
	int layer_base[LYE_CRTC] = { 0 };
	int ret = 0;

	if (!g_orig_layering_ioctl)
		return -ENODEV;

	memcpy(&a15, data, sizeof(a15));
	memset(&a16, 0, sizeof(a16));

	for (d = 0; d < LYE_CRTC; d++) {
		a16.disp_mode[d] = a15.disp_mode[d];
		a16.disp_mode_idx[d] = a15.disp_mode_idx[d];
		a16.layer_num[d] = a15.layer_num[d];
		a16.gles_head[d] = a15.gles_head[d];
		a16.gles_tail[d] = a15.gles_tail[d];

		/*
		 * A12 DrmHrt::fillDispLayer() zeroes m_disp_layer and only sets
		 * gles_head/tail = -1 for active displays, leaving (0, 0) on
		 * inactive displays with layer_num == 0.
		 * A15 (5.10) check_disp_info() checked (layer_num != 0 && gtail >= layer_num),
		 * whereas A16 (6.12) dropped `layer_num != 0` so gtail=0 >= layer_num=0
		 * fails check_disp_info() with "[HRT] gles invalid, disp:1, head:0, tail:0".
		 * Normalize inactive displays to (-1, -1) for A16 check_disp_info().
		 */
		if (a16.layer_num[d] == 0 &&
		    a16.gles_head[d] >= 0 && a16.gles_tail[d] >= a16.gles_head[d]) {
			a16.gles_head[d] = -1;
			a16.gles_tail[d] = -1;
		}

		if (a15.layer_num[d] > 0) {
			if (a15.layer_num[d] > MAX_LAYERS_PER_CALL ||
			    total_layers + a15.layer_num[d] > MAX_LAYERS_PER_CALL) {
				pr_err("drm_a12_compat: layer_num[%d]=%d exceeds cap\n",
				       d, a15.layer_num[d]);
				hrt_err++;
				return -EINVAL;
			}
			total_layers += a15.layer_num[d];
		}
	}

	a16.hrt_num = a15.hrt_num;
	a16.disp_idx = a15.disp_idx;
	a16.disp_list = a15.disp_list;
	a16.res_idx = a15.res_idx;
	a16.hrt_weight = a15.hrt_weight;
	a16.hrt_idx = a15.hrt_idx;

	mutex_lock(&g_hrt_lock);

	hrt_calls++;
	last_in_ln0 = a15.layer_num[0];
	last_in_dm0 = a15.disp_mode[0];
	last_in_ghead0 = a15.gles_head[0];
	last_in_gtail0 = a15.gles_tail[0];

	if (total_layers > 0) {
		u_scratch = get_user_scratch();
		if (IS_ERR_VALUE(u_scratch)) {
			mutex_unlock(&g_hrt_lock);
			return (int)(long)u_scratch;
		}
		u_cur = u_scratch;

		for (d = 0; d < LYE_CRTC; d++) {
			int n = a15.layer_num[d];

			if (n <= 0)
				continue;

			if (!a15.input_config[d]) {
				pr_err("drm_a12_compat: NULL input_config[%d] with n=%d\n",
				       d, n);
				mutex_unlock(&g_hrt_lock);
				return -EFAULT;
			}

			layer_base[d] = base;

			if (copy_from_user(&g_k15[base], a15.input_config[d],
					   (size_t)n * sizeof(struct a15_drm_mtk_layer_config))) {
				pr_err("drm_a12_compat: copy_from_user input_config[%d] failed\n", d);
				mutex_unlock(&g_hrt_lock);
				return -EFAULT;
			}

			for (j = 0; j < n; j++) {
				struct a15_drm_mtk_layer_config *s = &g_k15[base + j];
				struct a16_drm_mtk_layer_config *t = &g_k16[base + j];

				memset(t, 0, sizeof(*t));
				memcpy(t, s, 56);
				t->buffer_alloc_id = 0;
				t->compress = s->compress;
				t->secure = s->secure;
			}

			a16.input_config[d] = (struct a16_drm_mtk_layer_config __user *)u_cur;
			if (copy_to_user(a16.input_config[d], &g_k16[base],
					 (size_t)n * sizeof(struct a16_drm_mtk_layer_config))) {
				mutex_unlock(&g_hrt_lock);
				return -EFAULT;
			}
			u_cur += (size_t)n * sizeof(struct a16_drm_mtk_layer_config);

			/* Provide zeroed (or translated) 360B/layer mml_cfg buffer */
			memset(&g_kmml[base * A16_MML_FRAME_INFO_SIZE], 0,
			       (size_t)n * A16_MML_FRAME_INFO_SIZE);
			if (a15.mml_cfg[d]) {
				for (j = 0; j < n; j++) {
					const u8 __user *src_m = (const u8 __user *)a15.mml_cfg[d] +
								 (size_t)j * A15_MML_FRAME_INFO_SIZE;
					u8 *dst_m = &g_kmml[(base + j) * A16_MML_FRAME_INFO_SIZE];

					if (copy_from_user(dst_m, src_m, A15_MML_FRAME_INFO_SIZE))
						memset(dst_m, 0, A16_MML_FRAME_INFO_SIZE);
				}
			}

			a16.mml_cfg[d] = (void __user *)u_cur;
			if (copy_to_user(a16.mml_cfg[d],
					 &g_kmml[base * A16_MML_FRAME_INFO_SIZE],
					 (size_t)n * A16_MML_FRAME_INFO_SIZE)) {
				mutex_unlock(&g_hrt_lock);
				return -EFAULT;
			}
			u_cur += (size_t)n * A16_MML_FRAME_INFO_SIZE;
			base += n;
		}
	}

	ret = g_orig_layering_ioctl(dev, &a16, file_priv);

	if (ret == 0) {
		for (d = 0; d < LYE_CRTC; d++) {
			int n = a15.layer_num[d];

			if (n <= 0 || !a16.input_config[d])
				continue;

			a15.gles_head[d] = a16.gles_head[d];
			a15.gles_tail[d] = a16.gles_tail[d];

			if (copy_from_user(&g_k16[layer_base[d]], a16.input_config[d],
					   (size_t)n * sizeof(struct a16_drm_mtk_layer_config))) {
				ret = -EFAULT;
				break;
			}

			for (j = 0; j < n; j++) {
				struct a16_drm_mtk_layer_config *s = &g_k16[layer_base[d] + j];
				struct a15_drm_mtk_layer_config *t = &g_k15[layer_base[d] + j];

				memcpy(t, s, 56);
				t->compress = s->compress;
				t->secure = s->secure;
				t->pad[0] = 0;
				t->pad[1] = 0;
			}

			if (d == 0)
				last_out_ovl0 = g_k15[layer_base[d]].ovl_id;

			if (copy_to_user(a15.input_config[d], &g_k15[layer_base[d]],
					 (size_t)n * sizeof(struct a15_drm_mtk_layer_config))) {
				ret = -EFAULT;
				break;
			}
		}

		a15.hrt_num = a16.hrt_num;
		a15.disp_idx = a16.disp_idx;
		a15.disp_list = a16.disp_list;
		a15.res_idx = a16.res_idx;
		a15.hrt_weight = a16.hrt_weight;
		a15.hrt_idx = a16.hrt_idx;

		last_out_hrt = a15.hrt_num;
		last_out_ghead0 = a15.gles_head[0];
		last_out_gtail0 = a15.gles_tail[0];
		last_out_hrt_idx = a15.hrt_idx;
		if (ret == 0 && a15.hrt_num != -1)
			hrt_ok++;
		else if (ret == 0)
			hrt_neg_hrt++;
		else
			hrt_err++;

		memcpy(data, &a15, sizeof(a15));
	} else {
		hrt_err++;
	}

	mutex_unlock(&g_hrt_lock);
	return ret;
}

static int a12_crtc_set_property(struct drm_crtc *crtc,
				 struct drm_crtc_state *state,
				 struct drm_property *property,
				 uint64_t val)
{
	if (property == g_prop_skip_config)
		return 0;
	if (g_orig_crtc_set_prop)
		return g_orig_crtc_set_prop(crtc, state, property, val);
	return -EINVAL;
}

static int a12_crtc_get_property(struct drm_crtc *crtc,
				 const struct drm_crtc_state *state,
				 struct drm_property *property,
				 uint64_t *val)
{
	if (property == g_prop_skip_config) {
		*val = 0;
		return 0;
	}
	if (g_orig_crtc_get_prop)
		return g_orig_crtc_get_prop(crtc, state, property, val);
	return -EINVAL;
}

static int a12_plane_set_property(struct drm_plane *plane,
				  struct drm_plane_state *state,
				  struct drm_property *property,
				  uint64_t val)
{
	if (property == g_prop_plane_alpha) {
		u8 a8 = (u8)(val & 0xFF);

		state->alpha = ((u16)a8 << 8) | a8;
		return 0;
	}
	if (property == g_prop_alpha_con) {
		state->pixel_blend_mode = val ? DRM_MODE_BLEND_PREMULTI :
						DRM_MODE_BLEND_PIXEL_NONE;
		return 0;
	}
	if (g_orig_plane_set_prop)
		return g_orig_plane_set_prop(plane, state, property, val);
	return -EINVAL;
}

static int a12_plane_get_property(struct drm_plane *plane,
				  const struct drm_plane_state *state,
				  struct drm_property *property,
				  uint64_t *val)
{
	if (property == g_prop_plane_alpha) {
		*val = state->alpha >> 8;
		return 0;
	}
	if (property == g_prop_alpha_con) {
		*val = (state->pixel_blend_mode != DRM_MODE_BLEND_PIXEL_NONE) ? 1 : 0;
		return 0;
	}
	if (g_orig_plane_get_prop)
		return g_orig_plane_get_prop(plane, state, property, val);
	return -EINVAL;
}

/* Attach property without triggering WARN_ON(dev->registered) */
static void attach_prop_quiet(struct drm_mode_object *obj,
			      struct drm_property *prop, u64 init_val)
{
	int count;

	if (!obj || !obj->properties || !prop)
		return;
	count = obj->properties->count;
	if (count >= DRM_OBJECT_MAX_PROPERTY) {
		pr_err("drm_a12_compat: obj %u out of property slots (%d)\n",
		       obj->id, count);
		return;
	}
	obj->properties->properties[count] = prop;
	obj->properties->values[count] = init_val;
	obj->properties->count = count + 1;
}

static int match_mtk_drm_dev(struct device *dev, const void *data)
{
	return dev->driver && dev->driver->name &&
	       strcmp(dev->driver->name, "mediatek-drm") == 0;
}

static int resolve_vm_mmap(void)
{
	struct kprobe kp = {
		.symbol_name = "vm_mmap",
	};
	int ret;

	ret = register_kprobe(&kp);
	if (ret < 0) {
		pr_err("drm_a12_compat: kprobe vm_mmap failed (%d)\n", ret);
		return ret;
	}
	g_vm_mmap = (vm_mmap_fn_t)kp.addr;
	unregister_kprobe(&kp);
	pr_info("drm_a12_compat: resolved vm_mmap=%ps\n", g_vm_mmap);
	return g_vm_mmap ? 0 : -ENOENT;
}

/*
 * 3. Android 12 libhfmanager.so -> Linux 6.12 hf_manager.ko ioctl ABI bridge.
 *
 * A12 libhfmanager.so encodes all 8 ioctls with sizeof(struct ioctl_packet) == 0x44:
 *   0xc0446101 (REGISTER_STATUS)  -> A16 0xc0086101 (size 8, exact prefix!)
 *   0x40446102 (BIAS_DATA)        -> A16 0x40086102 (size 8, exact prefix!)
 *   0x40446103 (CALI_DATA)        -> A16 0x40086103 (size 8, exact prefix!)
 *   0x40446104 (TEMP_DATA)        -> A16 0x40086104 (size 8, exact prefix!)
 *   0x40446105 (TEST_DATA)        -> A16 0x40086105 (size 8, exact prefix!)
 *   0xc0446106 (SENSOR_INFO)      -> A16 0xc02c6106 (size 44 = 4+40, exact prefix!)
 *   0xc0446107 (CUST_DATA)        -> A16 0xc0446107 (size 68, already identical)
 *   0xc0446108 (READY_STATUS)     -> A16 0xc0086108 (size 8, exact prefix!)
 *
 * All byte offsets (+0 sensor_type, +4 status / 40-byte sensor_info) match
 * identically between A12 and A16, so translating cmd (x1) in-place at entry
 * to hf_manager_ioctl() requires zero buffer repacking or RO memory writes.
 */
static int hf_ioctl_pre_handler(struct kprobe *p, struct pt_regs *regs)
{
	unsigned int cmd = (unsigned int)regs->regs[1];

	hf_calls++;
	hf_last_cmd = cmd;
	switch (cmd) {
	case 0xc0446101U:
		regs->regs[1] = 0xc0086101U;
		hf_xlated++;
		break;
	case 0x40446102U:
		regs->regs[1] = 0x40086102U;
		hf_xlated++;
		break;
	case 0x40446103U:
		regs->regs[1] = 0x40086103U;
		hf_xlated++;
		break;
	case 0x40446104U:
		regs->regs[1] = 0x40086104U;
		hf_xlated++;
		break;
	case 0x40446105U:
		regs->regs[1] = 0x40086105U;
		hf_xlated++;
		break;
	case 0xc0446106U:
		regs->regs[1] = 0xc02c6106U;
		hf_xlated++;
		break;
	case 0xc0446108U:
		regs->regs[1] = 0xc0086108U;
		hf_xlated++;
		break;
	default:
		break;
	}
	return 0;
}

static struct kprobe g_kp_hf = {
	.symbol_name = "hf_manager_ioctl",
	.pre_handler = hf_ioctl_pre_handler,
};

/* ---- ARM64 instruction decoders & symbol lookup helper ---- */
static inline s64 sign_extend_21(u32 v)
{
	if (v & (1U << 20))
		return (s64)(v | ~0x1FFFFFU);
	return (s64)v;
}

static unsigned long decode_adrp(const u32 *pc, u32 insn, u32 expected_rd)
{
	u32 immhi, immlo;
	s64 imm;

	if ((insn & 0x9F00001FU) != (0x90000000U | (expected_rd & 0x1FU)))
		return 0;
	immhi = (insn >> 5) & 0x7FFFFU;
	immlo = (insn >> 29) & 0x3U;
	imm = sign_extend_21((immhi << 2) | immlo) << 12;
	return ((unsigned long)pc & ~0xFFFUL) + (unsigned long)imm;
}

static unsigned long decode_add_lo12(unsigned long page, u32 insn, u32 expected_rn)
{
	u32 imm12;

	if ((insn & 0xFFC003E0U) != (0x91000000U | ((expected_rn & 0x1FU) << 5)))
		return 0;
	imm12 = (insn >> 10) & 0xFFFU;
	return page + imm12;
}

static unsigned long decode_ldst32_lo12(unsigned long page, u32 insn,
					u32 expected_rn, bool is_load)
{
	u32 imm12;
	u32 base = is_load ? 0xB9400000U : 0xB9000000U;

	if ((insn & 0xFFC003E0U) != (base | ((expected_rn & 0x1FU) << 5)))
		return 0;
	imm12 = (insn >> 10) & 0xFFFU;
	return page + (imm12 * 4UL);
}

static unsigned long decode_ldr64_lo12(unsigned long page, u32 insn,
				       u32 expected_rn)
{
	u32 imm12;

	if ((insn & 0xFFC003E0U) != (0xF9400000U | ((expected_rn & 0x1FU) << 5)))
		return 0;
	imm12 = (insn >> 10) & 0xFFFU;
	return page + (imm12 * 8UL);
}

static void *resolve_sym(const char *name)
{
	struct kprobe kp = { .symbol_name = name };
	void *addr = NULL;

	if (register_kprobe(&kp) == 0) {
		addr = kp.addr;
		unregister_kprobe(&kp);
	}
	return addr;
}

/*
 * 4. CCCI md_type_at_lk A15 LK tag fixer + boot_data telemetry.
 */
typedef int (*get_md_img_type_fn_t)(void);
typedef int (*find_args_fn_t)(char *name, unsigned char *buf, unsigned int size);

static noinline __nocfi int call_get_md_img_type(get_md_img_type_fn_t fn)
{
	return fn();
}

static noinline __nocfi int call_find_args(find_args_fn_t fn, char *name,
					   unsigned char *buf, unsigned int sz)
{
	return fn(name, buf, sz);
}

static void fix_ccci_md_type(void)
{
	get_md_img_type_fn_t fn_get;
	find_args_fn_t fn_find;
	unsigned char hdr[32];
	const u32 *insns;
	unsigned long page, addr;
	u32 *p_md_type;
	int ret, orig;

	fn_get = (get_md_img_type_fn_t)resolve_sym("get_md_img_type");
	fn_find = (find_args_fn_t)resolve_sym("mtk_ccci_find_args_val");
	if (!fn_get || !fn_find)
		return;

	orig = call_get_md_img_type(fn_get);
	ccci_orig_md_type = orig;
	ccci_md_type = orig;

	memset(hdr, 0, sizeof(hdr));
	ret = call_find_args(fn_find, "hdr_tbl_inf", hdr, sizeof(hdr));
	if (ret <= 0x0e)
		return;

	ccci_hdr_md_type = (int)hdr[0x0e];

	/* Decode get_md_img_type: insn[1]=adrp x9, insn[3]=ldr w9,[x9,#lo12] */
	insns = (const u32 *)fn_get;
	page = decode_adrp(&insns[1], insns[1], 9);
	addr = page ? decode_ldst32_lo12(page, insns[3], 9, true) : 0;
	if (!addr) {
		pr_err("drm_a12_compat: failed to decode md_type_at_lk\n");
		ccci_fixed_md_type = 1;
		return;
	}

	p_md_type = (u32 *)addr;
	if ((int)*p_md_type == orig && orig > 14 &&
	    hdr[0x0e] >= 1 && hdr[0x0e] <= 14) {
		WRITE_ONCE(*p_md_type, (u32)hdr[0x0e]);
		smp_wmb();
		ccci_md_type = call_get_md_img_type(fn_get);
		pr_info("drm_a12_compat: fixed ccci md_type_at_lk: %d -> %d\n",
			orig, ccci_md_type);
	}
	ccci_fixed_md_type = 1;
}

static int ccci_boot_pre_handler(struct kprobe *p, struct pt_regs *regs)
{
	const u32 *data = (const u32 *)regs->regs[0];
	int len = (int)regs->regs[1];

	ccci_boot_calls++;
	if (data && len >= 12) {
		ccci_boot_d0 = data[0];
		ccci_boot_d4 = data[4];
		ccci_boot_d11 = data[11];
		memcpy(ccci_boot_rat, (const char *)&data[5], 24);
		ccci_boot_rat[24] = '\0';
	}
	return 0;
}

static struct kprobe g_kp_ccci = {
	.symbol_name = "ccci_md_set_boot_data",
	.pre_handler = ccci_boot_pre_handler,
};

/*
 * 5. VCU ioctl ABI bridge (A15 88B struct share_obj -> A16 72B share_obj).
 */
#define VCU_SET_OBJECT_A15     0x40587600U
#define VCU_SET_OBJECT_A16     0x40487600U
#define VCU_GET_OBJECT_A15     0xC0587609U
#define VCU_GET_OBJECT_A16     0xC0487609U
#define VCU_GET_LOG_OBJECT_A15 0xC058760AU
#define VCU_GET_LOG_OBJECT_A16 0xC048760AU

static int vcu_ioctl_pre_handler(struct kprobe *p, struct pt_regs *regs)
{
	u32 cmd = (u32)regs->regs[1];

	vcu_calls++;
	switch (cmd) {
	case VCU_SET_OBJECT_A15:
		regs->regs[1] = VCU_SET_OBJECT_A16;
		vcu_xlated++;
		break;
	case VCU_GET_OBJECT_A15:
		regs->regs[1] = VCU_GET_OBJECT_A16;
		vcu_xlated++;
		break;
	case VCU_GET_LOG_OBJECT_A15:
		regs->regs[1] = VCU_GET_LOG_OBJECT_A16;
		vcu_xlated++;
		break;
	default:
		break;
	}
	return 0;
}

static struct kprobe g_kp_vcu_compat = {
	.symbol_name = "mtk_vcu_unlocked_compat_ioctl",
	.pre_handler = vcu_ioctl_pre_handler,
};
static struct kprobe g_kp_vcu_native = {
	.symbol_name = "mtk_vcu_unlocked_ioctl",
	.pre_handler = vcu_ioctl_pre_handler,
};

/*
 * 6. TNEK 1000-byte read compat (A12 vendor.tne@1.0-service vs A16 1032B).
 */
typedef void *(*tnek_get_node_fn_t)(void);
typedef void (*tnek_free_node_fn_t)(void *node);
typedef ssize_t (*fop_read_fn_t)(struct file *, char __user *, size_t, loff_t *);

static tnek_get_node_fn_t g_tnek_get_node;
static tnek_free_node_fn_t g_tnek_free_node;
static u32 *g_tne_read_start;
static wait_queue_head_t *g_tne_readwait;
static struct file_operations g_tnek_compat_fops;
static fop_read_fn_t g_orig_tnek_read;
static bool g_tnek_fops_ready;

static noinline __nocfi void *call_tnek_get_node(void)
{
	return g_tnek_get_node();
}

static noinline __nocfi void call_tnek_free_node(void *node)
{
	g_tnek_free_node(node);
}

static noinline __nocfi ssize_t call_orig_tnek_read(struct file *filp,
						    char __user *buf,
						    size_t count, loff_t *ppos)
{
	return g_orig_tnek_read(filp, buf, count, ppos);
}

static ssize_t a12_tnek_read(struct file *filp, char __user *buf,
			     size_t count, loff_t *ppos)
{
	void *node;
	int ret;

	tnek_reads++;
	if (count >= 0x408 && g_orig_tnek_read)
		return call_orig_tnek_read(filp, buf, count, ppos);

	if (count < 0x3e8)
		return -ENOMEM;

	for (;;) {
		node = call_tnek_get_node();
		if (node)
			break;
		if (filp->f_flags & O_NONBLOCK)
			return -EAGAIN;
		ret = wait_event_interruptible(*g_tne_readwait,
					       READ_ONCE(*g_tne_read_start) == 1);
		if (ret)
			return -ERESTARTSYS;
		WRITE_ONCE(*g_tne_read_start, 0);
	}

	if (copy_to_user(buf, (const char *)node + 0x10, 0x3e8)) {
		call_tnek_free_node(node);
		return -ENOMEM;
	}
	call_tnek_free_node(node);
	return 0x3e8;
}

static int tnek_open_pre_handler(struct kprobe *p, struct pt_regs *regs)
{
	struct file *filp = (struct file *)regs->regs[1];

	if (!filp || !filp->f_op)
		return 0;

	tnek_opens++;
	if (!g_tnek_fops_ready) {
		g_tnek_compat_fops = *filp->f_op;
		g_orig_tnek_read = filp->f_op->read;
		g_tnek_compat_fops.read = a12_tnek_read;
		smp_wmb();
		g_tnek_fops_ready = true;
	}
	filp->f_op = &g_tnek_compat_fops;
	return 0;
}

static struct kprobe g_kp_tnek_open = {
	.symbol_name = "tnek_open",
	.pre_handler = tnek_open_pre_handler,
};

static void try_hook_tnek(void)
{
	void *wake_addr;
	const u32 *insns;
	unsigned long p1, p2, a_start, a_wait;

	if (tnek_hooked)
		return;

	g_tnek_get_node = (tnek_get_node_fn_t)resolve_sym("tnek_get_node_from_list");
	g_tnek_free_node = (tnek_free_node_fn_t)resolve_sym("tnek_free_node");
	wake_addr = resolve_sym("tnek_wake_up_poll_and_read");
	if (!g_tnek_get_node || !g_tnek_free_node || !wake_addr)
		return;

	insns = (const u32 *)wake_addr;
	p1 = decode_adrp(&insns[3], insns[3], 8);
	a_start = p1 ? decode_ldst32_lo12(p1, insns[10], 8, false) : 0;
	p2 = decode_adrp(&insns[12], insns[12], 0);
	a_wait = p2 ? decode_add_lo12(p2, insns[13], 0) : 0;
	if (!a_start || !a_wait)
		return;

	g_tne_read_start = (u32 *)a_start;
	g_tne_readwait = (wait_queue_head_t *)a_wait;

	g_kp_tnek_open.addr = NULL;
	g_kp_tnek_open.flags = 0;
	if (register_kprobe(&g_kp_tnek_open) == 0) {
		tnek_hooked = 1;
		pr_info("drm_a12_compat: hooked tnek_open (start=%px waitq=%px)\n",
			g_tne_read_start, g_tne_readwait);
	}
}

/*
 * 7. Camera cam_mem_ioctl 88B <-> 104B ABI bridge.
 */
#define CAM_MEM_MAP_A15    0xC0584900U
#define CAM_MEM_MAP_A16    0xC0684900U
#define CAM_MEM_UNMAP_A15  0x40584901U
#define CAM_MEM_UNMAP_A16  0x40684901U

typedef long (*fop_ioctl_fn_t)(struct file *, unsigned int, unsigned long);

static struct file_operations g_cam_mem_fops;
static fop_ioctl_fn_t g_orig_cam_mem_ioctl;
static fop_ioctl_fn_t g_orig_cam_mem_compat_ioctl;
static bool g_cam_mem_fops_ready;
static DEFINE_MUTEX(g_cam_mem_lock);
static struct mm_scratch_slot g_cam_mm[MM_CACHE_SLOTS];
static int g_cam_mm_next;

static noinline __nocfi long call_orig_cam_ioctl(fop_ioctl_fn_t fn,
						 struct file *filp,
						 unsigned int cmd,
						 unsigned long arg)
{
	return fn(filp, cmd, arg);
}

static unsigned long get_cam_scratch(void)
{
	struct mm_struct *mm = current->mm;
	pid_t tgid = current->tgid;
	unsigned long addr;
	int i;

	if (!mm || !g_vm_mmap)
		return (unsigned long)-EFAULT;

	for (i = 0; i < MM_CACHE_SLOTS; i++) {
		if (g_cam_mm[i].mm == mm && g_cam_mm[i].tgid == tgid &&
		    g_cam_mm[i].u_addr)
			return g_cam_mm[i].u_addr;
	}

	addr = call_vm_mmap(PAGE_SIZE);
	if (IS_ERR_VALUE(addr))
		return addr;

	i = g_cam_mm_next;
	g_cam_mm_next = (g_cam_mm_next + 1) % MM_CACHE_SLOTS;
	g_cam_mm[i].mm = mm;
	g_cam_mm[i].tgid = tgid;
	g_cam_mm[i].u_addr = addr;
	return addr;
}

static long a12_cam_mem_ioctl_common(struct file *filp, unsigned int cmd,
				     unsigned long arg, fop_ioctl_fn_t orig)
{
	u8 k15[0x58];
	u8 k16[0x68];
	unsigned int new_cmd;
	unsigned long u_buf;
	long ret;

	cam_mem_calls++;
	if (cmd == CAM_MEM_MAP_A15)
		new_cmd = CAM_MEM_MAP_A16;
	else if (cmd == CAM_MEM_UNMAP_A15)
		new_cmd = CAM_MEM_UNMAP_A16;
	else
		return call_orig_cam_ioctl(orig, filp, cmd, arg);

	if (copy_from_user(k15, (const void __user *)arg, sizeof(k15)))
		return -EFAULT;

	memset(k16, 0, sizeof(k16));
	memcpy(k16, k15, 0x54);
	*(u64 *)&k16[0x58] = (u64)(*(u32 *)&k15[0x54]);

	mutex_lock(&g_cam_mem_lock);
	u_buf = get_cam_scratch();
	if (IS_ERR_VALUE(u_buf)) {
		mutex_unlock(&g_cam_mem_lock);
		return (long)u_buf;
	}
	if (copy_to_user((void __user *)u_buf, k16, sizeof(k16))) {
		mutex_unlock(&g_cam_mem_lock);
		return -EFAULT;
	}
	cam_mem_xlated++;
	ret = call_orig_cam_ioctl(orig, filp, new_cmd, u_buf);
	if (ret == 0 && cmd == CAM_MEM_MAP_A15) {
		if (copy_from_user(k16, (const void __user *)u_buf, sizeof(k16))) {
			mutex_unlock(&g_cam_mem_lock);
			return -EFAULT;
		}
		memcpy(k15, k16, 0x54);
		*(u32 *)&k15[0x54] = (u32)(*(u64 *)&k16[0x58]);
		if (copy_to_user((void __user *)arg, k15, sizeof(k15)))
			ret = -EFAULT;
	}
	mutex_unlock(&g_cam_mem_lock);
	return ret;
}

static long a12_cam_mem_unlocked_ioctl(struct file *filp, unsigned int cmd,
				       unsigned long arg)
{
	return a12_cam_mem_ioctl_common(filp, cmd, arg, g_orig_cam_mem_ioctl);
}

static long a12_cam_mem_compat_ioctl(struct file *filp, unsigned int cmd,
				     unsigned long arg)
{
	fop_ioctl_fn_t orig = g_orig_cam_mem_compat_ioctl ?
			      g_orig_cam_mem_compat_ioctl : g_orig_cam_mem_ioctl;
	return a12_cam_mem_ioctl_common(filp, cmd, arg, orig);
}

static int cam_mem_open_pre_handler(struct kprobe *p, struct pt_regs *regs)
{
	struct file *filp = (struct file *)regs->regs[1];

	if (!filp || !filp->f_op)
		return 0;

	cam_mem_opens++;
	if (!g_cam_mem_fops_ready) {
		g_cam_mem_fops = *filp->f_op;
		g_orig_cam_mem_ioctl = filp->f_op->unlocked_ioctl;
		g_orig_cam_mem_compat_ioctl = filp->f_op->compat_ioctl;
		if (g_orig_cam_mem_ioctl)
			g_cam_mem_fops.unlocked_ioctl = a12_cam_mem_unlocked_ioctl;
		if (g_orig_cam_mem_compat_ioctl)
			g_cam_mem_fops.compat_ioctl = a12_cam_mem_compat_ioctl;
		smp_wmb();
		g_cam_mem_fops_ready = true;
	}
	filp->f_op = &g_cam_mem_fops;
	return 0;
}

static struct kprobe g_kp_cam_mem = {
	.symbol_name = "cam_mem_open",
	.pre_handler = cam_mem_open_pre_handler,
};

/*
 * 8. Sensorhub timesync 56B -> 24B (0x30 -> 0x10) fix for A15 scp_a WDT crash.
 */
static int sensor_ctrl_send_pre_handler(struct kprobe *p, struct pt_regs *regs)
{
	u8 *ctrl = (u8 *)regs->regs[0];
	u32 size = (u32)regs->regs[1];

	ts_calls++;
	if (ctrl && ctrl[1] == 0x00 && ctrl[2] == 0x0a &&
	    ctrl[3] == 0x30 && size == 0x38) {
		ctrl[3] = 0x10;
		regs->regs[1] = 0x18;
		ts_fixed++;
	}
	return 0;
}

static struct kprobe g_kp_ts = {
	.symbol_name = "sensor_comm_ctrl_send",
	.pre_handler = sensor_ctrl_send_pre_handler,
};

/*
 * 9. Elliptic ultrasound cleanup(0) fix:
 *    elliptic_ultrasound init_module creates /dev/elliptic0..1 (cdev_add +
 *    device_create), fails elliptic_data_io_initialize() on A15 scp_a (no IPI
 *    57), then calls elliptic_driver_cleanup(0) skipping cdev_del &
 *    device_destroy (leaving orphaned /dev/elliptic0..1 that collide with FM
 *    radio major 488 -> 144k/sec fm_ops_read CPU storm!).
 *    Hook elliptic_driver_cleanup during MODULE_STATE_COMING:
 *      - when w0 == 0 && *elliptic_devices != NULL, change w0 -> 2
 *      - skip the buggy unlocked bl _raw_spin_unlock at +0x58 (regs->pc += 4)
 */
static void **g_ell_devices_ptr;
static bool g_ell_probes_active;

static int ell_cleanup_entry_pre(struct kprobe *p, struct pt_regs *regs)
{
	if ((int)regs->regs[0] == 0 &&
	    g_ell_devices_ptr && *g_ell_devices_ptr != NULL) {
		regs->regs[0] = 2;
		elliptic_fixed = 1;
	}
	return 0;
}

static int ell_skip_spin_unlock_pre(struct kprobe *p, struct pt_regs *regs)
{
	elliptic_skip_unlocks++;
	regs->pc = (unsigned long)p->addr + 4;
	return 1; /* skip probed bl _raw_spin_unlock */
}

static struct kprobe g_kp_ell_entry;
static struct kprobe g_kp_ell_skip;

static void unregister_elliptic_probes(void)
{
	if (!g_ell_probes_active)
		return;
	unregister_kprobe(&g_kp_ell_skip);
	unregister_kprobe(&g_kp_ell_entry);
	g_ell_probes_active = false;
}

static void attach_elliptic_coming_probes(void)
{
	void *fn;
	const u32 *insns;
	unsigned long page, dev_addr;

	if (g_ell_probes_active)
		return;

	fn = resolve_sym("elliptic_driver_cleanup");
	if (!fn)
		return;

	insns = (const u32 *)fn;
	/* insn[7] (+0x1c): adrp x22, elliptic_devices; insn[10] (+0x28): ldr x8, [x22, #lo12] */
	page = decode_adrp(&insns[7], insns[7], 22);
	dev_addr = page ? decode_ldr64_lo12(page, insns[10], 22) : 0;
	/* insn[22] (+0x58): bl _raw_spin_unlock (opcode 0x94......) */
	if (!dev_addr || (insns[22] & 0xFC000000U) != 0x94000000U) {
		pr_err("drm_a12_compat: elliptic_driver_cleanup signature mismatch (i7=%08x i10=%08x i22=%08x)\n",
		       insns[7], insns[10], insns[22]);
		return;
	}

	g_ell_devices_ptr = (void **)dev_addr;
	memset(&g_kp_ell_entry, 0, sizeof(g_kp_ell_entry));
	g_kp_ell_entry.addr = (kprobe_opcode_t *)fn;
	g_kp_ell_entry.pre_handler = ell_cleanup_entry_pre;

	memset(&g_kp_ell_skip, 0, sizeof(g_kp_ell_skip));
	g_kp_ell_skip.addr = (kprobe_opcode_t *)((char *)fn + 0x58);
	g_kp_ell_skip.pre_handler = ell_skip_spin_unlock_pre;

	if (register_kprobe(&g_kp_ell_entry) == 0) {
		if (register_kprobe(&g_kp_ell_skip) == 0) {
			g_ell_probes_active = true;
			pr_info("drm_a12_compat: armed elliptic_driver_cleanup(0->2) + skip _raw_spin_unlock!\n");
		} else {
			unregister_kprobe(&g_kp_ell_entry);
		}
	}
}

static struct delayed_work g_late_hook_work;
static struct delayed_work g_reverify_work;
static int g_late_hook_tries;
static int g_reverify_pass;

static int mdp_perm_fixed;
module_param(mdp_perm_fixed, int, 0444);
static int fdvt_perm_fixed;
module_param(fdvt_perm_fixed, int, 0444);
static int haptic_perm_fixed;
module_param(haptic_perm_fixed, int, 0444);
static int halo_cmd_fixed;
module_param(halo_cmd_fixed, int, 0444);
static int halo_chk_fixed;
module_param(halo_chk_fixed, int, 0444);
static int halo_i2c_fixed;
module_param(halo_i2c_fixed, int, 0444);
static int otg_perm_fixed;
module_param(otg_perm_fixed, int, 0444);
static unsigned int sysfs_relabel_ops;
module_param(sysfs_relabel_ops, uint, 0444);

/*
 * 10. Peripheral sysfs SELinux relabeling & late-probe device node permissions.
 *
 * A16 kernel modules relocate Active Halo (/sys/led/led -> odm:tran_led_core)
 * and USB OTG (/sys/devices/platform/odm/odm:tran_battery -> ../charger), so
 * stock A12 vendor_file_contexts leaves those sysfs targets as generic sysfs:s0
 * (causing EACCES for system_server LedNote and OTG_CTL writes). We persist
 * kernfs mode/uid/gid via inode->i_op->setattr (ATTR_FORCE) and apply the
 * exact stock A12 SELinux context via __vfs_setxattr_noperm (no sepolicy edits).
 */
typedef int (*vfs_setxattr_noperm_fn_t)(struct mnt_idmap *idmap,
					struct dentry *dentry,
					const char *name,
					const void *value, size_t size,
					int flags);
typedef ssize_t (*vfs_getxattr_fn_t)(struct dentry *dentry,
				     struct inode *inode,
				     const char *name, void *value,
				     size_t size);
typedef int (*inode_setattr_fn_t)(struct mnt_idmap *idmap,
				  struct dentry *dentry,
				  struct iattr *attr);

static vfs_setxattr_noperm_fn_t g_vfs_setxattr_noperm;
static vfs_getxattr_fn_t g_vfs_getxattr;
static bool g_xattr_syms_resolved;

static noinline __nocfi int call_vfs_setxattr_noperm(struct mnt_idmap *idmap,
						     struct dentry *dentry,
						     const char *name,
						     const void *value,
						     size_t size, int flags)
{
	return g_vfs_setxattr_noperm(idmap, dentry, name, value, size, flags);
}

static noinline __nocfi ssize_t call_vfs_getxattr(struct dentry *dentry,
						  struct inode *inode,
						  const char *name,
						  void *value, size_t size)
{
	return g_vfs_getxattr(dentry, inode, name, value, size);
}

static noinline __nocfi int call_inode_setattr(inode_setattr_fn_t fn,
					       struct mnt_idmap *idmap,
					       struct dentry *dentry,
					       struct iattr *ia)
{
	return fn(idmap, dentry, ia);
}

static void resolve_xattr_syms(void)
{
	if (g_xattr_syms_resolved)
		return;
	g_vfs_setxattr_noperm =
		(vfs_setxattr_noperm_fn_t)resolve_sym("__vfs_setxattr_noperm");
	g_vfs_getxattr =
		(vfs_getxattr_fn_t)resolve_sym("__vfs_getxattr");
	g_xattr_syms_resolved = true;
}

static int fix_one_sysfs_node(const char *fpath, const char *secctx,
			      umode_t mode, uid_t uid, gid_t gid)
{
	struct path path;
	struct inode *inode;
	struct mnt_idmap *idmap;
	int ok = 1;

	resolve_xattr_syms();

	if (kern_path(fpath, LOOKUP_FOLLOW, &path) != 0)
		return 0;

	inode = d_inode(path.dentry);
	if (!inode || !S_ISREG(inode->i_mode)) {
		path_put(&path);
		return 0;
	}

	idmap = mnt_idmap(path.mnt);
	inode_lock(inode);

	if ((inode->i_mode & 0777) != mode ||
	    !uid_eq(inode->i_uid, KUIDT_INIT(uid)) ||
	    !gid_eq(inode->i_gid, KGIDT_INIT(gid))) {
		if (inode->i_op && inode->i_op->setattr) {
			struct iattr ia = {
				.ia_valid = ATTR_FORCE | ATTR_MODE |
					    ATTR_UID | ATTR_GID,
				.ia_mode = (inode->i_mode & S_IFMT) | mode,
				.ia_uid = KUIDT_INIT(uid),
				.ia_gid = KGIDT_INIT(gid),
			};
			int rc = call_inode_setattr(inode->i_op->setattr,
						    idmap, path.dentry, &ia);
			if (rc == 0) {
				pr_info("drm_a12_compat: chmod/chown %s -> 0%o %u:%u\n",
					fpath, mode, uid, gid);
			} else {
				pr_warn("drm_a12_compat: setattr %s failed (%d)\n",
					fpath, rc);
				ok = 0;
			}
		} else {
			inode->i_mode = (inode->i_mode & S_IFMT) | mode;
			inode->i_uid = KUIDT_INIT(uid);
			inode->i_gid = KGIDT_INIT(gid);
		}
	}

	if (secctx && g_vfs_setxattr_noperm) {
		size_t want_len = strlen(secctx);
		bool need_xattr = true;

		if (g_vfs_getxattr) {
			char cur[128];
			ssize_t got = call_vfs_getxattr(path.dentry, inode,
							XATTR_NAME_SELINUX,
							cur, sizeof(cur) - 1);
			if (got > 0) {
				while (got > 0 && cur[got - 1] == '\0')
					got--;
				if ((size_t)got == want_len &&
				    memcmp(cur, secctx, want_len) == 0)
					need_xattr = false;
			}
		}

		if (need_xattr) {
			int rc = call_vfs_setxattr_noperm(idmap, path.dentry,
							  XATTR_NAME_SELINUX,
							  secctx,
							  want_len + 1, 0);
			if (rc == 0) {
				sysfs_relabel_ops++;
				pr_info("drm_a12_compat: relabeled %s -> %s\n",
					fpath, secctx);
			} else {
				pr_warn("drm_a12_compat: relabel %s failed (%d)\n",
					fpath, rc);
				ok = 0;
			}
		}
	} else if (secctx) {
		ok = 0;
	}

	inode_unlock(inode);
	path_put(&path);
	return ok;
}

static int fix_one_devnode(const char *devpath, umode_t mode, uid_t uid, gid_t gid)
{
	struct path path;
	struct inode *inode;

	if (kern_path(devpath, LOOKUP_FOLLOW, &path) != 0)
		return 0;
	inode = d_inode(path.dentry);
	if (inode && S_ISCHR(inode->i_mode)) {
		inode_lock(inode);
		if ((inode->i_mode & 0777) == 0600 &&
		    uid_eq(inode->i_uid, GLOBAL_ROOT_UID)) {
			inode->i_mode = (inode->i_mode & S_IFMT) | mode;
			inode->i_uid = KUIDT_INIT(uid);
			inode->i_gid = KGIDT_INIT(gid);
			pr_info("drm_a12_compat: fixed %s -> 0%o %u:%u\n",
				devpath, mode, uid, gid);
		}
		inode_unlock(inode);
		path_put(&path);
		return 1;
	}
	path_put(&path);
	return 0;
}

static void apply_peripheral_perms(bool force_recheck)
{
	if (force_recheck || !mdp_perm_fixed)
		mdp_perm_fixed = fix_one_devnode("/dev/mtk_mdp", 0660, 1000, 1000);
	if (force_recheck || !fdvt_perm_fixed)
		fdvt_perm_fixed = fix_one_devnode("/dev/camera-fdvt", 0660, 1000, 1006);
	if (force_recheck || !haptic_perm_fixed)
		haptic_perm_fixed = fix_one_devnode("/dev/aw8697_haptic", 0666, 1000, 1000);
	if (force_recheck || !halo_cmd_fixed)
		halo_cmd_fixed = fix_one_sysfs_node(
			"/sys/devices/platform/odm/odm:tran_led_core/tran_led_cmd",
			"u:object_r:sysfs_tran_led_file:s0", 0666, 1000, 1000);
	if (force_recheck || !halo_chk_fixed)
		halo_chk_fixed = fix_one_sysfs_node(
			"/sys/devices/platform/odm/odm:tran_led_core/tran_led_check",
			"u:object_r:sysfs_tran_led_file:s0", 0666, 1000, 1000);
	if (force_recheck || !halo_i2c_fixed)
		halo_i2c_fixed = fix_one_sysfs_node(
			"/sys/devices/platform/11ed0000.i2c/i2c-0/0-006a/tran_led_cmd",
			"u:object_r:sysfs_tran_led_file:s0", 0666, 1000, 1000);
	if (force_recheck || !otg_perm_fixed)
		otg_perm_fixed = fix_one_sysfs_node(
			"/sys/devices/platform/charger/OTG_CTL",
			"u:object_r:sysfs_OTG_CTL_file:s0", 0666, 1000, 1000);
}

/*
 * Re-verify sysfs SELinux labels & devnode perms across boot (+2s, +5s, +10s,
 * +20s) so any ueventd coldboot/hotplug restorecon race is caught and healed.
 */
static void reverify_worker(struct work_struct *work)
{
	static const unsigned int delays_ms[] = { 3000, 5000, 10000 };

	apply_peripheral_perms(true);
	if (g_reverify_pass < (int)ARRAY_SIZE(delays_ms)) {
		schedule_delayed_work(&g_reverify_work,
				      msecs_to_jiffies(delays_ms[g_reverify_pass]));
		g_reverify_pass++;
	}
}

static void late_hook_worker(struct work_struct *work)
{
	int ret;

	if (!hf_hooked) {
		g_kp_hf.addr = NULL;
		g_kp_hf.flags = 0;
		ret = register_kprobe(&g_kp_hf);
		if (ret == 0) {
			hf_hooked = 1;
			pr_info("drm_a12_compat: hooked hf_manager_ioctl (%ps)\n",
				g_kp_hf.addr);
		}
	}

	if (!ccci_fixed_md_type)
		fix_ccci_md_type();

	if (!ccci_hooked) {
		g_kp_ccci.addr = NULL;
		g_kp_ccci.flags = 0;
		ret = register_kprobe(&g_kp_ccci);
		if (ret == 0) {
			ccci_hooked = 1;
			pr_info("drm_a12_compat: hooked ccci_md_set_boot_data (%ps)\n",
				g_kp_ccci.addr);
		}
	}

	if (!vcu_hooked) {
		int r1, r2;

		g_kp_vcu_compat.addr = NULL;
		g_kp_vcu_compat.flags = 0;
		g_kp_vcu_native.addr = NULL;
		g_kp_vcu_native.flags = 0;
		r1 = register_kprobe(&g_kp_vcu_compat);
		r2 = register_kprobe(&g_kp_vcu_native);
		if (r1 == 0 && r2 == 0) {
			vcu_hooked = 1;
			pr_info("drm_a12_compat: hooked mtk_vcu compat+native ioctl!\n");
		} else {
			if (r1 == 0)
				unregister_kprobe(&g_kp_vcu_compat);
			if (r2 == 0)
				unregister_kprobe(&g_kp_vcu_native);
		}
	}

	if (!tnek_hooked)
		try_hook_tnek();

	if (!cam_mem_hooked) {
		g_kp_cam_mem.addr = NULL;
		g_kp_cam_mem.flags = 0;
		if (register_kprobe(&g_kp_cam_mem) == 0) {
			cam_mem_hooked = 1;
			pr_info("drm_a12_compat: hooked cam_mem_open (%ps)\n",
				g_kp_cam_mem.addr);
		}
	}

	if (!ts_hooked) {
		g_kp_ts.addr = NULL;
		g_kp_ts.flags = 0;
		if (register_kprobe(&g_kp_ts) == 0) {
			ts_hooked = 1;
			pr_info("drm_a12_compat: hooked sensor_comm_ctrl_send (%ps)\n",
				g_kp_ts.addr);
		}
	}

	apply_peripheral_perms(false);

	if ((!hf_hooked || !ccci_hooked || !ccci_fixed_md_type ||
	     !vcu_hooked || !tnek_hooked || !cam_mem_hooked || !ts_hooked ||
	     !mdp_perm_fixed || !fdvt_perm_fixed || !haptic_perm_fixed ||
	     !halo_cmd_fixed || !halo_chk_fixed || !halo_i2c_fixed ||
	     !otg_perm_fixed) &&
	    ++g_late_hook_tries < 120) {
		schedule_delayed_work(&g_late_hook_work, msecs_to_jiffies(200));
	}
}

static int drm_compat_module_notify(struct notifier_block *nb,
				    unsigned long action, void *data)
{
	struct module *mod = data;

	if (!mod)
		return NOTIFY_DONE;

	if (strcmp(mod->name, "elliptic_ultrasound") == 0) {
		if (action == MODULE_STATE_COMING)
			attach_elliptic_coming_probes();
		else if (action == MODULE_STATE_LIVE || action == MODULE_STATE_GOING)
			unregister_elliptic_probes();
		return NOTIFY_DONE;
	}

	if (action == MODULE_STATE_LIVE &&
	    (strcmp(mod->name, "ccci_util_lib") == 0 ||
	     strcmp(mod->name, "hf_manager") == 0 ||
	     strcmp(mod->name, "sensorhub") == 0 ||
	     strcmp(mod->name, "camera_mem") == 0 ||
	     strcmp(mod->name, "camera_fdvt_isp51") == 0 ||
	     strcmp(mod->name, "mdp_drv_mt6855") == 0 ||
	     strcmp(mod->name, "mtk_vcu") == 0 ||
	     strcmp(mod->name, "tnek") == 0 ||
	     strcmp(mod->name, "tran_led_core") == 0 ||
	     strcmp(mod->name, "leds_aw22xxx") == 0 ||
	     strcmp(mod->name, "tc_charger_framework") == 0 ||
	     strcmp(mod->name, "tc_otg_ctrl") == 0 ||
	     strcmp(mod->name, "richtap_haptic_hv") == 0)) {
		mod_delayed_work(system_wq, &g_late_hook_work, 0);
	}
	return NOTIFY_DONE;
}

static struct notifier_block g_mod_nb = {
	.notifier_call = drm_compat_module_notify,
};
static bool g_mod_nb_registered;

static int __init drm_a12_compat_init(void)
{
	struct device *pdev = NULL;
	struct drm_device *ddev = NULL;
	struct drm_crtc *crtc;
	struct drm_plane *plane;
	int attempt, i, found_idx = -1;
	int crtc_cnt = 0, plane_cnt = 0;
	int ret;

	/*
	 * Android 15 libvintf (RuntimeInfo::gkiAndroidReleaseToLevel) hard-aborts
	 * system_server when uname -r contains "-android16-" (only levels up to
	 * android15 / 202404 exist in A15 libvintf). Rewrite the single digit in
	 * current uts_ns->name.release (init_uts_ns) in-place: "-android16-" ->
	 * "-android15-" so uname -r reports "6.12.38-android15-5-..." while
	 * leaving module loading VERMAGIC_STRING untouched.
	 */
	{
		struct new_utsname *u = utsname();
		char *p = u ? strstr(u->release, "-android16-") : NULL;

		if (p && p[9] == '6') {
			p[9] = '5';
			smp_wmb();
			pr_info("drm_a12_compat: patched utsname release -> %s\n",
				u->release);
		}
	}

	ret = resolve_vm_mmap();
	if (ret)
		return ret;

	for (attempt = 0; attempt < 40; attempt++) {
		pdev = bus_find_device(&platform_bus_type, NULL, NULL,
				       match_mtk_drm_dev);
		if (pdev) {
			void *priv = dev_get_drvdata(pdev);

			if (priv) {
				struct drm_device *cand = *(struct drm_device **)priv;

				if (cand && !IS_ERR(cand) &&
				    cand->dev == pdev &&
				    cand->dev_private == priv &&
				    cand->driver && cand->driver->ioctls) {
					ddev = cand;
					break;
				}
			}
			put_device(pdev);
			pdev = NULL;
		}
		msleep(50);
	}

	if (!ddev) {
		pr_err("drm_a12_compat: timed out waiting for mediatek-drm device\n");
		return -ENODEV;
	}

	/* 1. Wrap DRM_IOCTL_MTK_LAYERING_RULE (0x45) */
	g_compat_ioctls = kmemdup(ddev->driver->ioctls,
				  ddev->driver->num_ioctls *
				  sizeof(struct drm_ioctl_desc),
				  GFP_KERNEL);
	if (!g_compat_ioctls) {
		put_device(pdev);
		return -ENOMEM;
	}

	for (i = 0; i < ddev->driver->num_ioctls; i++) {
		if (DRM_IOCTL_NR(g_compat_ioctls[i].cmd) == DRM_MTK_LAYERING_RULE_NR) {
			found_idx = i;
			break;
		}
	}

	if (found_idx < 0 || !g_compat_ioctls[found_idx].func) {
		pr_err("drm_a12_compat: ioctl 0x45 not found in mediatek_drm_v1\n");
		kfree(g_compat_ioctls);
		put_device(pdev);
		return -ENOENT;
	}

	g_orig_layering_ioctl = g_compat_ioctls[found_idx].func;
	g_compat_ioctls[found_idx].func = a12_mtk_layering_rule_ioctl;

	g_compat_driver = *ddev->driver;
	g_compat_driver.ioctls = g_compat_ioctls;

	/* 2. Create & attach missing A15 DRM properties */
	g_prop_skip_config = drm_property_create_range(ddev,
						       DRM_MODE_PROP_ATOMIC,
						       "SKIP_CONFIG",
						       0, 0xFFFFFFFFULL);
	g_prop_plane_alpha = drm_property_create_range(ddev,
						       DRM_MODE_PROP_ATOMIC,
						       "PLANE_PROP_PLANE_ALPHA",
						       0, 0xFFULL);
	g_prop_alpha_con = drm_property_create_range(ddev,
						     DRM_MODE_PROP_ATOMIC,
						     "PLANE_PROP_ALPHA_CON",
						     0, 1ULL);

	if (!g_prop_skip_config || !g_prop_plane_alpha || !g_prop_alpha_con) {
		pr_err("drm_a12_compat: failed to create DRM properties\n");
		kfree(g_compat_ioctls);
		put_device(pdev);
		return -ENOMEM;
	}

	drm_for_each_crtc(crtc, ddev) {
		if (!g_orig_crtc_set_prop && crtc->funcs) {
			g_compat_crtc_funcs = *crtc->funcs;
			g_orig_crtc_set_prop = crtc->funcs->atomic_set_property;
			g_orig_crtc_get_prop = crtc->funcs->atomic_get_property;
			g_compat_crtc_funcs.atomic_set_property = a12_crtc_set_property;
			g_compat_crtc_funcs.atomic_get_property = a12_crtc_get_property;
		}
		attach_prop_quiet(&crtc->base, g_prop_skip_config, 0);
		if (g_orig_crtc_set_prop)
			crtc->funcs = &g_compat_crtc_funcs;
		crtc_cnt++;
	}

	drm_for_each_plane(plane, ddev) {
		if (!g_orig_plane_set_prop && plane->funcs) {
			g_compat_plane_funcs = *plane->funcs;
			g_orig_plane_set_prop = plane->funcs->atomic_set_property;
			g_orig_plane_get_prop = plane->funcs->atomic_get_property;
			g_compat_plane_funcs.atomic_set_property = a12_plane_set_property;
			g_compat_plane_funcs.atomic_get_property = a12_plane_get_property;
		}
		attach_prop_quiet(&plane->base, g_prop_alpha_con, 1);
		attach_prop_quiet(&plane->base, g_prop_plane_alpha, 0xFF);
		if (g_orig_plane_set_prop)
			plane->funcs = &g_compat_plane_funcs;
		plane_cnt++;
	}

	/* Publish wrapped drm_driver after all tables are initialized */
	smp_wmb();
	ddev->driver = &g_compat_driver;

	put_device(pdev);

	INIT_DELAYED_WORK(&g_late_hook_work, late_hook_worker);
	INIT_DELAYED_WORK(&g_reverify_work, reverify_worker);
	if (register_module_notifier(&g_mod_nb) == 0)
		g_mod_nb_registered = true;
	schedule_delayed_work(&g_late_hook_work, msecs_to_jiffies(50));
	schedule_delayed_work(&g_reverify_work, msecs_to_jiffies(2000));

	pr_info("drm_a12_compat: READY! hooked ioctl 0x45 (idx=%d, orig=%ps), %d CRTCs, %d planes, armed v24 compat + sysfs relabel hooks\n",
		found_idx, g_orig_layering_ioctl, crtc_cnt, plane_cnt);
	return 0;
}

static void __exit drm_a12_compat_exit(void)
{
	if (g_mod_nb_registered)
		unregister_module_notifier(&g_mod_nb);
	cancel_delayed_work_sync(&g_late_hook_work);
	cancel_delayed_work_sync(&g_reverify_work);
	unregister_elliptic_probes();
	if (hf_hooked)
		unregister_kprobe(&g_kp_hf);
	if (ccci_hooked)
		unregister_kprobe(&g_kp_ccci);
	if (vcu_hooked) {
		unregister_kprobe(&g_kp_vcu_compat);
		unregister_kprobe(&g_kp_vcu_native);
	}
	if (tnek_hooked)
		unregister_kprobe(&g_kp_tnek_open);
	if (cam_mem_hooked)
		unregister_kprobe(&g_kp_cam_mem);
	if (ts_hooked)
		unregister_kprobe(&g_kp_ts);
}

module_init(drm_a12_compat_init);
module_exit(drm_a12_compat_exit);

MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Android 12 MTK hwcomposer ABI compat bridge for Linux 6.12 mediatek_drm_v1");
MODULE_AUTHOR("X6851B Linux 6.12 Port");
