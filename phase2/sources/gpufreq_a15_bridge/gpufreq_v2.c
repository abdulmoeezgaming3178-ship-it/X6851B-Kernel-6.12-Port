// SPDX-License-Identifier: GPL-2.0
/*
 * Copyright (C) 2021 MediaTek Inc.
 *
 * A15-GPUEB-compatible GPU-DVFS Wrapper Bridge for Infinix Note 40 Pro+ 5G (X6851B / MT6855)
 * Exposes the Android 16 Linux 6.12 mtk_gpufreq_wrapper ABI while speaking the exact
 * Android 15 (5.10) GPUEB IPI and shared-memory protocol to the untouched A15 gpueb_a firmware.
 */

#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/of_address.h>
#include <linux/of_device.h>
#include <linux/export.h>
#include <linux/printk.h>
#include <linux/mutex.h>
#include <linux/spinlock.h>
#include <linux/types.h>
#include <linux/io.h>
#include <linux/string.h>
#include <linux/soc/mediatek/mtk_tinysys_ipi.h>

#include <gpufreq_v2.h>
#include <gpufreq_mssv.h>
#include <gpufreq_debug.h>
#include <gpueb_ipi.h>
#include <gpueb_reserved_mem.h>
#include <gpueb_debug.h>
#include <gpueb_common.h>
#include <mtk_gpu_utility.h>

#if IS_ENABLED(CONFIG_MTK_PBM)
#include <mtk_pbm_gpu_cb.h>
#endif
#if IS_ENABLED(CONFIG_DEVAPC_ARCH_MULTI)
#include <linux/soc/mediatek/devapc_public.h>
#endif

/**
 * ===============================================
 * A15 GPUEB Wire Protocol (Binary-Verified on X6851B)
 * ===============================================
 */
#define A15_GPUFREQ_STATUS_MEM_SZ       (0x400)   /* 1 KB status region */
#define A15_GPUFREQ_DEBUG_MEM_SZ        (0xC00)   /* 3 KB debug/table region */
#define A15_GPUFREQ_IPI_TIMEOUT_MS      (10000)
#define A15_GPUFREQ_IPI_DATA_LEN        (sizeof(struct a15_gpufreq_ipi_data) / sizeof(unsigned int))

enum a15_gpufreq_ipi_cmd {
	A15_CMD_INIT_SHARED_MEM           = 0,
	A15_CMD_GET_FREQ_BY_IDX           = 1,
	A15_CMD_GET_POWER_BY_IDX          = 2,
	A15_CMD_GET_OPPIDX_BY_FREQ        = 3,
	A15_CMD_GET_LEAKAGE_POWER         = 4,
	A15_CMD_SET_LIMIT                 = 5,
	A15_CMD_POWER_CONTROL             = 6,
	A15_CMD_COMMIT                    = 7,
	A15_CMD_GET_DEBUG_OPP_INFO        = 8,
	A15_CMD_GET_DEBUG_LIMIT_INFO      = 9,
	A15_CMD_GET_WORKING_TABLE         = 10,
	A15_CMD_GET_SIGNED_TABLE          = 11,
	A15_CMD_GET_LIMIT_TABLE           = 12,
	A15_CMD_SWITCH_LIMIT              = 13,
	A15_CMD_FIX_TARGET_OPPIDX         = 14,
	A15_CMD_FIX_CUSTOM_FREQ_VOLT      = 15,
	A15_CMD_SET_STRESS_TEST           = 16,
	A15_CMD_SET_AGING_MODE            = 17,
	A15_CMD_SET_GPM_MODE              = 18,
	A15_CMD_SET_TEST_MODE             = 19,
	A15_CMD_NUM                       = 20,
};

static const char * const a15_ipi_cmd_name[A15_CMD_NUM + 1] = {
	"CMD_INIT_SHARED_MEM",
	"CMD_GET_FREQ_BY_IDX",
	"CMD_GET_POWER_BY_IDX",
	"CMD_GET_OPPIDX_BY_FREQ",
	"CMD_GET_LEAKAGE_POWER",
	"CMD_SET_LIMIT",
	"CMD_POWER_CONTROL",
	"CMD_COMMIT",
	"CMD_GET_DEBUG_OPP_INFO",
	"CMD_GET_DEBUG_LIMIT_INFO",
	"CMD_GET_WORKING_TABLE",
	"CMD_GET_SIGNED_TABLE",
	"CMD_GET_LIMIT_TABLE",
	"CMD_SWITCH_LIMIT",
	"CMD_FIX_TARGET_OPPIDX",
	"CMD_FIX_CUSTOM_FREQ_VOLT",
	"CMD_SET_STRESS_TEST",
	"CMD_SET_AGING_MODE",
	"CMD_SET_GPM_MODE",
	"CMD_SET_TEST_MODE",
	"CMD_NUM",
};

struct a15_gpufreq_ipi_data {
	enum a15_gpufreq_ipi_cmd cmd_id;
	unsigned int target;
	union {
		int oppidx;
		int return_value;
		unsigned int freq;
		unsigned int volt;
		unsigned int power;
		unsigned int power_state;
		unsigned int mode;
		struct {
			unsigned long long status_base;
			unsigned long long debug_base;
			unsigned int status_size;
			unsigned int debug_size;
		} addr;
		struct {
			unsigned int freq;
			unsigned int volt;
		} custom;
		struct {
			unsigned int limiter;
			int ceiling_info;
			int floor_info;
		} setlimit;
	} u;
};

struct a15_gpufreq_shared_status {
	int cur_oppidx_gpu;            /* +0x00 */
	int cur_oppidx_stack;          /* +0x04 */
	int opp_num_gpu;               /* +0x08 */
	int opp_num_stack;             /* +0x0c */
	unsigned int cur_fgpu;         /* +0x10 */
	unsigned int cur_fstack;       /* +0x14 */
	unsigned int cur_vgpu;         /* +0x18 */
	unsigned int cur_vstack;       /* +0x1c */
	unsigned int cur_vsram_gpu;    /* +0x20 */
	unsigned int cur_vsram_stack;  /* +0x24 */
	unsigned int cur_power_gpu;    /* +0x28 */
	unsigned int cur_power_stack;  /* +0x2c */
	unsigned int max_power_gpu;    /* +0x30 */
	unsigned int max_power_stack;  /* +0x34 */
	unsigned int min_power_gpu;    /* +0x38 */
	unsigned int min_power_stack;  /* +0x3c */
	unsigned int cur_ceiling_gpu;  /* +0x40 */
	unsigned int cur_floor_gpu;    /* +0x44 */
	unsigned int cur_ceiling_stack;/* +0x48 */
	unsigned int cur_floor_stack;  /* +0x4c */
	unsigned int cur_c_limiter_gpu;/* +0x50 */
	unsigned int cur_f_limiter_gpu;/* +0x54 */
	unsigned int cur_c_limiter_stack; /* +0x58 */
	unsigned int cur_f_limiter_stack; /* +0x5c */
	unsigned int power_control;    /* +0x60 */
	unsigned int dvfs_state;       /* +0x64 */
	unsigned int shader_present;   /* +0x68 */
	int power_count;               /* +0x6c */
	unsigned int aging_enable;     /* +0x70 */
	unsigned int avs_enable;       /* +0x74 */
	unsigned int sb_version;       /* +0x78 */
	unsigned int ptp_version;      /* +0x7c */
};

enum a15_gpuppm_limiter {
	A15_LIMIT_SEGMENT      = 0,
	A15_LIMIT_DEBUG        = 1,
	A15_LIMIT_THERMAL_AP   = 2,
	A15_LIMIT_THERMAL_EB   = 3,
	A15_LIMIT_SRAMRC       = 4,
	A15_LIMIT_BATT_OC      = 5,
	A15_LIMIT_BATT_PERCENT = 6,
	A15_LIMIT_LOW_BATT     = 7,
	A15_LIMIT_PBM          = 8,
	A15_LIMIT_APIBOOST     = 9,
	A15_LIMIT_FPSGO        = 10,
	A15_LIMIT_NUM          = 11,
};

static int a16_to_a15_limiter(enum gpuppm_limiter lim)
{
	switch (lim) {
	case LIMIT_SEGMENT:      return A15_LIMIT_SEGMENT;
	case LIMIT_DEBUG:        return A15_LIMIT_DEBUG;
	case LIMIT_THERMAL_AP:   return A15_LIMIT_THERMAL_AP;
	case LIMIT_THERMAL_EB:   return A15_LIMIT_THERMAL_EB;
	case LIMIT_SRAMRC:       return A15_LIMIT_SRAMRC;
	case LIMIT_BATT_OC:      return A15_LIMIT_BATT_OC;
	case LIMIT_BATT_PERCENT: return A15_LIMIT_BATT_PERCENT;
	case LIMIT_LOW_BATT:     return A15_LIMIT_LOW_BATT;
	case LIMIT_PBM:          return A15_LIMIT_PBM;
	case LIMIT_APIBOOST:     return A15_LIMIT_APIBOOST;
	case LIMIT_POWERHAL:     return A15_LIMIT_FPSGO;
	default:                 return -1;
	}
}

static unsigned int a15_to_a16_limiter(unsigned int lim)
{
	switch (lim) {
	case A15_LIMIT_SEGMENT:      return LIMIT_SEGMENT;
	case A15_LIMIT_DEBUG:        return LIMIT_DEBUG;
	case A15_LIMIT_THERMAL_AP:   return LIMIT_THERMAL_AP;
	case A15_LIMIT_THERMAL_EB:   return LIMIT_THERMAL_EB;
	case A15_LIMIT_SRAMRC:       return LIMIT_SRAMRC;
	case A15_LIMIT_BATT_OC:      return LIMIT_BATT_OC;
	case A15_LIMIT_BATT_PERCENT: return LIMIT_BATT_PERCENT;
	case A15_LIMIT_LOW_BATT:     return LIMIT_LOW_BATT;
	case A15_LIMIT_PBM:          return LIMIT_PBM;
	case A15_LIMIT_APIBOOST:     return LIMIT_APIBOOST;
	case A15_LIMIT_FPSGO:        return LIMIT_POWERHAL;
	default:                     return LIMIT_SEGMENT;
	}
}

/**
 * ===============================================
 * Local Function Declaration
 * ===============================================
 */
static int gpufreq_wrapper_pdrv_probe(struct platform_device *pdev);
static int gpufreq_gpueb_init(void);
static void gpufreq_init_external_callback(void);
static int gpufreq_ipi_to_gpueb(struct a15_gpufreq_ipi_data data);
static int gpufreq_validate_target(unsigned int *target);
static void gpufreq_sync_shadow_from_a15(void);
static void gpufreq_dump_external_status(char *log_buf, int *log_len, int log_size);
static void gpufreq_dump_internal_status(char *log_buf, int *log_len, int log_size);
static void gpufreq_dump_shared_status(char *log_buf, int *log_len, int log_size);

/**
 * ===============================================
 * Local Variable Definition
 * ===============================================
 */
static const struct of_device_id g_gpufreq_wrapper_of_match[] = {
	{ .compatible = "mediatek,gpufreq_wrapper" },
	{ /* sentinel */ }
};
static struct platform_driver g_gpufreq_wrapper_pdrv = {
	.probe = gpufreq_wrapper_pdrv_probe,
	.remove = NULL,
	.driver = {
		.name = "gpufreq_wrapper",
		.owner = THIS_MODULE,
		.of_match_table = g_gpufreq_wrapper_of_match,
	},
};

static struct gpufreq_platform_fp *gpufreq_fp;
static struct gpuppm_platform_fp *gpuppm_fp;
static struct a15_gpufreq_ipi_data g_a15_recv_msg;
static struct gpufreq_shared_status g_a16_shadow_status;
static struct gpufreq_shared_status *g_shared_status = &g_a16_shadow_status;
static volatile struct a15_gpufreq_shared_status *g_a15_status;
static void *g_a15_debug_va;
static phys_addr_t g_shared_mem_pa;
static int g_ipi_channel = -1;
static unsigned int g_gpufreq_wrapper_ready;
static unsigned int g_gpufreq_platform_ready;
static unsigned int g_dual_buck;
static unsigned int g_gpueb_support;
static unsigned int g_gpufreq_bringup;
static unsigned int g_abort_state;
static raw_spinlock_t gpufreq_ipi_lock;
static raw_spinlock_t gpufreq_power_lock;

/**
 * ===============================================
 * External Function Callback
 * ===============================================
 */
unsigned long (*ged_get_last_commit_idx_fp)(void);
EXPORT_SYMBOL(ged_get_last_commit_idx_fp);
unsigned long (*ged_get_last_commit_top_idx_fp)(void);
EXPORT_SYMBOL(ged_get_last_commit_top_idx_fp);
unsigned long (*ged_get_last_commit_stack_idx_fp)(void);
EXPORT_SYMBOL(ged_get_last_commit_stack_idx_fp);
void (*ged_notify_gpu_fix_opp_fp)(int gpu_opp, int stack_opp);
EXPORT_SYMBOL(ged_notify_gpu_fix_opp_fp);
void (*ged_notify_dcs_fix_opp_fp)(int opp_idx, int core_num);
EXPORT_SYMBOL(ged_notify_dcs_fix_opp_fp);
void (*ged_notify_gpu_fix_freq_volt_fp)(unsigned int fgpu, unsigned int vgpu,
	unsigned int fstack, unsigned int vtstack);
EXPORT_SYMBOL(ged_notify_gpu_fix_freq_volt_fp);

#if IS_ENABLED(CONFIG_DEVAPC_ARCH_MULTI)
static bool gpufreq_devapc_vio_callback(void);
static bool gpufreq_bus_tracker_vio_callback(int slave_type);
struct devapc_power_callbacks devapc_cb_gpu = {
	.type = DEVAPC_TYPE_GPU,
	.query_power = gpufreq_devapc_vio_callback,
};
struct devapc_power_callbacks devapc_cb_gpu1 = {
	.type = DEVAPC_TYPE_GPU1,
	.query_power = gpufreq_devapc_vio_callback,
};
struct devapc_excep_callbacks bus_tracker_cb = {
	.type = DEVAPC_TYPE_GPU1,
	.handle_excep = gpufreq_bus_tracker_vio_callback,
};
#endif /* CONFIG_DEVAPC_ARCH_MULTI */

/**
 * ===============================================
 * Shadow Status Sync (A15 live shared mem -> A16 shadow)
 * ===============================================
 */
static void gpufreq_sync_shadow_from_a15(void)
{
	struct a15_gpufreq_shared_status snap;

	if (!g_a15_status)
		return;

	memcpy(&snap, (const void *)g_a15_status, sizeof(snap));

	g_a16_shadow_status.magic                = GPUFREQ_MAGIC_NUMBER;
	g_a16_shadow_status.cur_oppidx_gpu       = snap.cur_oppidx_gpu;
	g_a16_shadow_status.cur_oppidx_stack     = snap.cur_oppidx_stack;
	g_a16_shadow_status.opp_num_gpu          = snap.opp_num_gpu;
	g_a16_shadow_status.opp_num_stack        = snap.opp_num_stack;
	if (!g_a16_shadow_status.signed_opp_num_gpu)
		g_a16_shadow_status.signed_opp_num_gpu = snap.opp_num_gpu;
	g_a16_shadow_status.power_count          = snap.power_count;
	g_a16_shadow_status.buck_count           = snap.power_count > 0 ? 1 : 0;
	g_a16_shadow_status.mtcmos_count         = snap.power_count > 0 ? 1 : 0;
	g_a16_shadow_status.cg_count             = snap.power_count > 0 ? 1 : 0;
	g_a16_shadow_status.active_count         = snap.power_count > 0 ? 1 : 0;
	if (g_a16_shadow_status.temperature == 0)
		g_a16_shadow_status.temperature  = 35;
	g_a16_shadow_status.cur_fgpu             = snap.cur_fgpu;
	g_a16_shadow_status.cur_fstack           = snap.cur_fstack;
	g_a16_shadow_status.cur_out_fgpu         = snap.cur_fgpu;
	g_a16_shadow_status.cur_out_fstack       = snap.cur_fstack;
	g_a16_shadow_status.cur_vgpu             = snap.cur_vgpu;
	g_a16_shadow_status.cur_vstack           = snap.cur_vstack;
	g_a16_shadow_status.cur_vsram_gpu        = snap.cur_vsram_gpu;
	g_a16_shadow_status.cur_vsram_stack      = snap.cur_vsram_stack;
	g_a16_shadow_status.cur_power_gpu        = snap.cur_power_gpu;
	g_a16_shadow_status.cur_power_stack      = snap.cur_power_stack;
	g_a16_shadow_status.max_power_gpu        = snap.max_power_gpu;
	g_a16_shadow_status.max_power_stack      = snap.max_power_stack;
	g_a16_shadow_status.min_power_gpu        = snap.min_power_gpu;
	g_a16_shadow_status.min_power_stack      = snap.min_power_stack;
	g_a16_shadow_status.cur_ceiling          = snap.cur_ceiling_gpu;
	g_a16_shadow_status.cur_floor            = snap.cur_floor_gpu;
	g_a16_shadow_status.cur_c_limiter        = a15_to_a16_limiter(snap.cur_c_limiter_gpu);
	g_a16_shadow_status.cur_f_limiter        = a15_to_a16_limiter(snap.cur_f_limiter_gpu);
	g_a16_shadow_status.power_control        = snap.power_control;
	g_a16_shadow_status.active_sleep_control = 0;
	g_a16_shadow_status.dvfs_state           = snap.dvfs_state;
	g_a16_shadow_status.shader_present       = snap.shader_present;
	g_a16_shadow_status.avs_enable           = snap.avs_enable;
	g_a16_shadow_status.sb_version           = snap.sb_version;
	g_a16_shadow_status.ptp_version          = snap.ptp_version;
	g_a16_shadow_status.dual_buck            = g_dual_buck;
}

/**
 * ===============================================
 * External Function Definition
 * ===============================================
 */
unsigned int gpufreq_bringup(void)
{
	return g_gpufreq_bringup;
}
EXPORT_SYMBOL(gpufreq_bringup);

unsigned int gpufreq_wrapper_ready(void)
{
	return g_gpufreq_wrapper_ready;
}
EXPORT_SYMBOL(gpufreq_wrapper_ready);

unsigned int gpufreq_driver_ready(void)
{
	return g_gpufreq_wrapper_ready && g_gpufreq_platform_ready;
}
EXPORT_SYMBOL(gpufreq_driver_ready);

unsigned int gpufreq_power_ctrl_enable(void)
{
	gpufreq_sync_shadow_from_a15();
	return g_shared_status ? g_shared_status->power_control : 0;
}
EXPORT_SYMBOL(gpufreq_power_ctrl_enable);

unsigned int gpufreq_active_sleep_ctrl_enable(void)
{
	return 0;
}
EXPORT_SYMBOL(gpufreq_active_sleep_ctrl_enable);

unsigned int gpufreq_get_power_state(void)
{
	gpufreq_sync_shadow_from_a15();
	if (g_shared_status)
		return g_shared_status->power_count > 0 ? GPU_PWR_ON : GPU_PWR_OFF;
	return GPU_PWR_OFF;
}
EXPORT_SYMBOL(gpufreq_get_power_state);

unsigned int gpufreq_get_dvfs_state(void)
{
	gpufreq_sync_shadow_from_a15();
	return g_shared_status ? g_shared_status->dvfs_state : DVFS_DISABLE;
}
EXPORT_SYMBOL(gpufreq_get_dvfs_state);

unsigned int gpufreq_get_shader_present(void)
{
	gpufreq_sync_shadow_from_a15();
	return g_shared_status ? g_shared_status->shader_present : 0;
}
EXPORT_SYMBOL(gpufreq_get_shader_present);

unsigned int gpufreq_get_segment_id(void)
{
	gpufreq_sync_shadow_from_a15();
	return g_shared_status ? g_shared_status->segment_id : 0;
}
EXPORT_SYMBOL(gpufreq_get_segment_id);

unsigned int gpufreq_get_checker_result(void)
{
	return g_shared_status ? g_shared_status->checker_result : 0;
}
EXPORT_SYMBOL(gpufreq_get_checker_result);

void gpufreq_dump_infra_status(void)
{
	gpufreq_sync_shadow_from_a15();
	gpueb_dump_status(NULL, NULL, 0);
	gpufreq_dump_shared_status(NULL, NULL, 0);
	gpufreq_dump_external_status(NULL, NULL, 0);
	gpufreq_dump_internal_status(NULL, NULL, 0);
}
EXPORT_SYMBOL(gpufreq_dump_infra_status);

void gpufreq_dump_infra_status_logbuffer(char *log_buf, int *log_len, int log_size)
{
	gpufreq_sync_shadow_from_a15();
	gpueb_dump_status(log_buf, log_len, log_size);
	gpufreq_dump_shared_status(log_buf, log_len, log_size);
	gpufreq_dump_external_status(log_buf, log_len, log_size);
	gpufreq_dump_internal_status(log_buf, log_len, log_size);
}
EXPORT_SYMBOL(gpufreq_dump_infra_status_logbuffer);

unsigned int gpufreq_get_cur_freq(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return 0;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->cur_fstack : g_shared_status->cur_fgpu;
}
EXPORT_SYMBOL(gpufreq_get_cur_freq);

unsigned int gpufreq_get_cur_out_freq(enum gpufreq_target target)
{
	return gpufreq_get_cur_freq(target);
}
EXPORT_SYMBOL(gpufreq_get_cur_out_freq);

unsigned int gpufreq_get_cur_avg_freq(enum gpufreq_target target)
{
	return gpufreq_get_cur_freq(target);
}
EXPORT_SYMBOL(gpufreq_get_cur_avg_freq);

unsigned int gpufreq_get_cur_volt(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return 0;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->cur_vstack : g_shared_status->cur_vgpu;
}
EXPORT_SYMBOL(gpufreq_get_cur_volt);

unsigned int gpufreq_get_cur_vsram(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return 0;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->cur_vsram_stack : g_shared_status->cur_vsram_gpu;
}
EXPORT_SYMBOL(gpufreq_get_cur_vsram);

unsigned int gpufreq_get_cur_power(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return 0;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->cur_power_stack : g_shared_status->cur_power_gpu;
}
EXPORT_SYMBOL(gpufreq_get_cur_power);

unsigned int gpufreq_get_max_power(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return 0;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->max_power_stack : g_shared_status->max_power_gpu;
}
EXPORT_SYMBOL(gpufreq_get_max_power);

unsigned int gpufreq_get_min_power(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return 0;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->min_power_stack : g_shared_status->min_power_gpu;
}
EXPORT_SYMBOL(gpufreq_get_min_power);

int gpufreq_get_cur_oppidx(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return -1;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->cur_oppidx_stack : g_shared_status->cur_oppidx_gpu;
}
EXPORT_SYMBOL(gpufreq_get_cur_oppidx);

int gpufreq_get_opp_num(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return -1;
	gpufreq_sync_shadow_from_a15();
	return (target == TARGET_STACK) ? g_shared_status->opp_num_stack : g_shared_status->opp_num_gpu;
}
EXPORT_SYMBOL(gpufreq_get_opp_num);

unsigned int gpufreq_get_freq_by_idx(enum gpufreq_target target, int oppidx)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	unsigned int freq = 0;
	unsigned long flags;

	if (gpufreq_validate_target(&target))
		return 0;

	if (target == TARGET_GPU && oppidx >= 0 && oppidx < g_a16_shadow_status.opp_num_gpu &&
	    oppidx < GPUFREQ_MAX_OPP_NUM && g_a16_shadow_status.working_table_gpu[oppidx].freq)
		return g_a16_shadow_status.working_table_gpu[oppidx].freq;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_GET_FREQ_BY_IDX;
		send_msg.target = target;
		send_msg.u.oppidx = oppidx;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			freq = g_a15_recv_msg.u.freq;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		return freq;
	}

	if (target == TARGET_STACK && gpufreq_fp && gpufreq_fp->get_fstack_by_idx)
		freq = gpufreq_fp->get_fstack_by_idx(oppidx);
	else if (target == TARGET_GPU && gpufreq_fp && gpufreq_fp->get_fgpu_by_idx)
		freq = gpufreq_fp->get_fgpu_by_idx(oppidx);

	return freq;
}
EXPORT_SYMBOL(gpufreq_get_freq_by_idx);

unsigned int gpufreq_get_power_by_idx(enum gpufreq_target target, int oppidx)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	unsigned int power = 0;
	unsigned long flags;

	if (gpufreq_validate_target(&target))
		return 0;

	if (target == TARGET_GPU && oppidx >= 0 && oppidx < g_a16_shadow_status.opp_num_gpu &&
	    oppidx < GPUFREQ_MAX_OPP_NUM && g_a16_shadow_status.working_table_gpu[oppidx].freq)
		return g_a16_shadow_status.working_table_gpu[oppidx].power;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_GET_POWER_BY_IDX;
		send_msg.target = target;
		send_msg.u.oppidx = oppidx;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			power = g_a15_recv_msg.u.power;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		return power;
	}

	if (target == TARGET_STACK && gpufreq_fp && gpufreq_fp->get_pstack_by_idx)
		power = gpufreq_fp->get_pstack_by_idx(oppidx);
	else if (target == TARGET_GPU && gpufreq_fp && gpufreq_fp->get_pgpu_by_idx)
		power = gpufreq_fp->get_pgpu_by_idx(oppidx);

	return power;
}
EXPORT_SYMBOL(gpufreq_get_power_by_idx);

int gpufreq_get_oppidx_by_freq(enum gpufreq_target target, unsigned int freq)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int oppidx = -1;
	unsigned long flags;

	if (gpufreq_validate_target(&target))
		return -1;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_GET_OPPIDX_BY_FREQ;
		send_msg.target = target;
		send_msg.u.freq = freq;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			oppidx = g_a15_recv_msg.u.oppidx;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		return oppidx;
	}

	if (target == TARGET_STACK && gpufreq_fp && gpufreq_fp->get_idx_by_fstack)
		oppidx = gpufreq_fp->get_idx_by_fstack(freq);
	else if (target == TARGET_GPU && gpufreq_fp && gpufreq_fp->get_idx_by_fgpu)
		oppidx = gpufreq_fp->get_idx_by_fgpu(freq);

	return oppidx;
}
EXPORT_SYMBOL(gpufreq_get_oppidx_by_freq);

unsigned int gpufreq_get_leakage_power(enum gpufreq_target target, unsigned int volt)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	unsigned int p_leakage = 0;
	unsigned long flags;

	if (gpufreq_validate_target(&target))
		return 0;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_GET_LEAKAGE_POWER;
		send_msg.target = target;
		send_msg.u.volt = volt;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			p_leakage = g_a15_recv_msg.u.power;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		return p_leakage;
	}

	if (target == TARGET_STACK && gpufreq_fp && gpufreq_fp->get_lkg_pstack)
		p_leakage = gpufreq_fp->get_lkg_pstack(volt, 30);
	else if (target == TARGET_GPU && gpufreq_fp && gpufreq_fp->get_lkg_pgpu)
		p_leakage = gpufreq_fp->get_lkg_pgpu(volt, 30);

	return p_leakage;
}
EXPORT_SYMBOL(gpufreq_get_leakage_power);

unsigned int gpufreq_get_dynamic_power(enum gpufreq_target target,
	unsigned int freq, unsigned int volt)
{
	unsigned int p_dynamic = 0;

	if (gpufreq_validate_target(&target))
		return 0;

	if (target == TARGET_STACK && gpufreq_fp && gpufreq_fp->get_dyn_pstack)
		p_dynamic = gpufreq_fp->get_dyn_pstack(freq, volt);
	else if (target == TARGET_GPU && gpufreq_fp && gpufreq_fp->get_dyn_pgpu)
		p_dynamic = gpufreq_fp->get_dyn_pgpu(freq, volt);

	return p_dynamic;
}
EXPORT_SYMBOL(gpufreq_get_dynamic_power);

int gpufreq_get_cur_temperature(void)
{
	gpufreq_sync_shadow_from_a15();
	return g_shared_status ? g_shared_status->temperature : 35;
}
EXPORT_SYMBOL(gpufreq_get_cur_temperature);

int gpufreq_power_control(enum gpufreq_power_state power)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int ret = GPUFREQ_SUCCESS;
	unsigned long pwr_flags, ipi_flags;

	if (!gpufreq_power_ctrl_enable())
		return GPUFREQ_SUCCESS;

	raw_spin_lock_irqsave(&gpufreq_power_lock, pwr_flags);

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, ipi_flags);
		send_msg.cmd_id = A15_CMD_POWER_CONTROL;
		send_msg.u.power_state = power;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			ret = g_a15_recv_msg.u.return_value;
		else
			ret = GPUFREQ_EINVAL;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, ipi_flags);
		gpufreq_sync_shadow_from_a15();
		goto done_unlock;
	}

	if (gpufreq_fp && gpufreq_fp->power_control)
		ret = gpufreq_fp->power_control(power);
	else
		ret = GPUFREQ_ENOENT;

done_unlock:
	if (unlikely(ret < 0))
		GPUFREQ_LOGE("fail to control power state: %s (%d)",
			power ? "GPU_PWR_ON" : "GPU_PWR_OFF", ret);

	raw_spin_unlock_irqrestore(&gpufreq_power_lock, pwr_flags);
	return ret;
}
EXPORT_SYMBOL(gpufreq_power_control);

int gpufreq_active_sleep_control(enum gpufreq_power_state power)
{
	GPUFREQ_UNREFERENCED(power);
	return GPUFREQ_SUCCESS;
}
EXPORT_SYMBOL(gpufreq_active_sleep_control);

int gpufreq_commit(enum gpufreq_target target, int oppidx)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int ret = GPUFREQ_SUCCESS;
	unsigned long flags;

	ret = gpufreq_validate_target(&target);
	if (ret)
		return ret;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_COMMIT;
		send_msg.target = target;
		send_msg.u.oppidx = oppidx;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			ret = g_a15_recv_msg.u.return_value;
		else
			ret = GPUFREQ_EINVAL;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		gpufreq_sync_shadow_from_a15();
		return ret;
	}

	if (gpuppm_fp && gpuppm_fp->limited_commit)
		ret = gpuppm_fp->limited_commit(target, oppidx);
	else
		ret = GPUFREQ_ENOENT;

	return ret;
}
EXPORT_SYMBOL(gpufreq_commit);

int gpufreq_dual_commit(int gpu_oppidx, int stack_oppidx)
{
	GPUFREQ_UNREFERENCED(stack_oppidx);
	return gpufreq_commit(TARGET_GPU, gpu_oppidx);
}
EXPORT_SYMBOL(gpufreq_dual_commit);

int gpufreq_set_limit(enum gpufreq_target target,
	enum gpuppm_limiter limiter, int ceiling_info, int floor_info)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int ret = GPUFREQ_SUCCESS;
	int a15_lim;
	unsigned long flags;

	ret = gpufreq_validate_target(&target);
	if (ret)
		return ret;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		a15_lim = a16_to_a15_limiter(limiter);
		if (a15_lim < 0)
			return GPUFREQ_SUCCESS;

		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_SET_LIMIT;
		send_msg.target = target;
		send_msg.u.setlimit.limiter = (unsigned int)a15_lim;
		send_msg.u.setlimit.ceiling_info = ceiling_info;
		send_msg.u.setlimit.floor_info = floor_info;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			ret = g_a15_recv_msg.u.return_value;
		else
			ret = GPUFREQ_EINVAL;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		gpufreq_sync_shadow_from_a15();
		return ret;
	}

	if (gpuppm_fp && gpuppm_fp->set_limit)
		ret = gpuppm_fp->set_limit(target, limiter, ceiling_info, floor_info, true);
	else
		ret = GPUFREQ_ENOENT;

	return ret;
}
EXPORT_SYMBOL(gpufreq_set_limit);

int gpufreq_get_cur_limit_idx(enum gpufreq_target target, enum gpuppm_limit_type limit)
{
	if (gpufreq_validate_target(&target))
		return -1;
	if (limit >= GPUPPM_INVALID || limit < 0)
		return -1;

	gpufreq_sync_shadow_from_a15();
	if (limit == GPUPPM_CEILING)
		return g_shared_status->cur_ceiling;
	if (limit == GPUPPM_FLOOR)
		return g_shared_status->cur_floor;
	return -1;
}
EXPORT_SYMBOL(gpufreq_get_cur_limit_idx);

unsigned int gpufreq_get_cur_limiter(enum gpufreq_target target, enum gpuppm_limit_type limit)
{
	if (gpufreq_validate_target(&target))
		return 0;
	if (limit >= GPUPPM_INVALID || limit < 0)
		return 0;

	gpufreq_sync_shadow_from_a15();
	if (limit == GPUPPM_CEILING)
		return g_shared_status->cur_c_limiter;
	if (limit == GPUPPM_FLOOR)
		return g_shared_status->cur_f_limiter;
	return 0;
}
EXPORT_SYMBOL(gpufreq_get_cur_limiter);

struct gpufreq_core_mask_info *gpufreq_get_core_mask_table(void)
{
	if (gpufreq_fp && gpufreq_fp->get_core_mask_table)
		return gpufreq_fp->get_core_mask_table();
	return NULL;
}
EXPORT_SYMBOL(gpufreq_get_core_mask_table);

unsigned int gpufreq_get_core_num(void)
{
	if (gpufreq_fp && gpufreq_fp->get_core_num)
		return gpufreq_fp->get_core_num();
	return 0;
}
EXPORT_SYMBOL(gpufreq_get_core_num);

void gpufreq_pdca_config(enum gpufreq_power_state power)
{
	GPUFREQ_UNREFERENCED(power);
}
EXPORT_SYMBOL(gpufreq_pdca_config);

void gpufreq_fake_mtcmos_control(enum gpufreq_power_state power)
{
	if (power == GPU_PWR_ON)
		gpufreq_set_mfgsys_config(CONFIG_FAKE_MTCMOS_CTRL, FEAT_ENABLE);
	else if (power == GPU_PWR_OFF)
		gpufreq_set_mfgsys_config(CONFIG_FAKE_MTCMOS_CTRL, FEAT_DISABLE);
}
EXPORT_SYMBOL(gpufreq_fake_mtcmos_control);

int gpufreq_update_debug_opp_info(void)
{
	gpufreq_sync_shadow_from_a15();
	return GPUFREQ_SUCCESS;
}

const struct gpufreq_opp_info *gpufreq_get_working_table(enum gpufreq_target target)
{
	if (gpufreq_validate_target(&target))
		return NULL;
	return (target == TARGET_STACK) ?
		g_a16_shadow_status.working_table_stack :
		g_a16_shadow_status.working_table_gpu;
}
EXPORT_SYMBOL(gpufreq_get_working_table);

int gpufreq_switch_limit(enum gpufreq_target target,
	enum gpuppm_limiter limiter, int c_enable, int f_enable)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int ret = GPUFREQ_SUCCESS;
	int a15_lim;
	unsigned long flags;

	ret = gpufreq_validate_target(&target);
	if (ret)
		return ret;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		a15_lim = a16_to_a15_limiter(limiter);
		if (a15_lim < 0)
			return GPUFREQ_SUCCESS;

		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_SWITCH_LIMIT;
		send_msg.target = target;
		send_msg.u.setlimit.limiter = (unsigned int)a15_lim;
		send_msg.u.setlimit.ceiling_info = c_enable;
		send_msg.u.setlimit.floor_info = f_enable;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			ret = g_a15_recv_msg.u.return_value;
		else
			ret = GPUFREQ_EINVAL;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		gpufreq_sync_shadow_from_a15();
		return ret;
	}

	if (gpuppm_fp && gpuppm_fp->switch_limit)
		ret = gpuppm_fp->switch_limit(target, limiter, c_enable, f_enable, true);
	else
		ret = GPUFREQ_ENOENT;

	return ret;
}

int gpufreq_fix_target_oppidx(enum gpufreq_target target, int oppidx)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int ret = GPUFREQ_SUCCESS;
	unsigned long flags;

	ret = gpufreq_validate_target(&target);
	if (ret)
		return ret;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_FIX_TARGET_OPPIDX;
		send_msg.target = target;
		send_msg.u.oppidx = oppidx;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			ret = g_a15_recv_msg.u.return_value;
		else
			ret = GPUFREQ_EINVAL;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		gpufreq_sync_shadow_from_a15();
	} else if (target == TARGET_GPU && gpufreq_fp && gpufreq_fp->fix_target_oppidx_gpu) {
		ret = gpufreq_fp->fix_target_oppidx_gpu(oppidx);
	} else {
		ret = GPUFREQ_ENOENT;
	}

	if (likely(!ret) && ged_notify_gpu_fix_opp_fp)
		ged_notify_gpu_fix_opp_fp(oppidx, oppidx);

	return ret;
}

int gpufreq_fix_dual_target_oppidx(int gpu_oppidx, int stack_oppidx)
{
	GPUFREQ_UNREFERENCED(stack_oppidx);
	return gpufreq_fix_target_oppidx(TARGET_GPU, gpu_oppidx);
}

int gpufreq_fix_custom_freq_volt(enum gpufreq_target target,
	unsigned int freq, unsigned int volt)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int ret = GPUFREQ_SUCCESS;
	unsigned long flags;

	ret = gpufreq_validate_target(&target);
	if (ret)
		return ret;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_FIX_CUSTOM_FREQ_VOLT;
		send_msg.target = target;
		send_msg.u.custom.freq = freq;
		send_msg.u.custom.volt = volt;
		if (!gpufreq_ipi_to_gpueb(send_msg))
			ret = g_a15_recv_msg.u.return_value;
		else
			ret = GPUFREQ_EINVAL;
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		gpufreq_sync_shadow_from_a15();
	} else if (target == TARGET_GPU && gpufreq_fp && gpufreq_fp->fix_custom_freq_volt_gpu) {
		ret = gpufreq_fp->fix_custom_freq_volt_gpu(freq, volt);
	} else {
		ret = GPUFREQ_ENOENT;
	}

	if (likely(!ret) && ged_notify_gpu_fix_freq_volt_fp)
		ged_notify_gpu_fix_freq_volt_fp(freq, volt, freq, volt);

	return ret;
}

int gpufreq_fix_dual_custom_freq_volt(unsigned int fgpu, unsigned int vgpu,
	unsigned int fstack, unsigned int vstack)
{
	GPUFREQ_UNREFERENCED(fstack);
	GPUFREQ_UNREFERENCED(vstack);
	return gpufreq_fix_custom_freq_volt(TARGET_GPU, fgpu, vgpu);
}

int gpufreq_set_mfgsys_config(enum gpufreq_config_target target, enum gpufreq_config_value val)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	int ret = GPUFREQ_SUCCESS;
	unsigned long flags;

	if (g_gpueb_support && g_gpufreq_wrapper_ready) {
		if (target == CONFIG_STRESS_TEST)
			send_msg.cmd_id = A15_CMD_SET_STRESS_TEST;
		else if (target == CONFIG_MARGIN)
			send_msg.cmd_id = A15_CMD_SET_AGING_MODE;
		else if (target == CONFIG_GPM1)
			send_msg.cmd_id = A15_CMD_SET_GPM_MODE;
		else if (target == CONFIG_TEST_MODE)
			send_msg.cmd_id = A15_CMD_SET_TEST_MODE;
		else
			return GPUFREQ_SUCCESS; /* A16-only config; no-op on A15 GPUEB */

		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.u.mode = (unsigned int)val;
		ret = gpufreq_ipi_to_gpueb(send_msg);
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
		return ret;
	}

	if (gpufreq_fp && gpufreq_fp->set_mfgsys_config)
		gpufreq_fp->set_mfgsys_config(target, val);

	return ret;
}
EXPORT_SYMBOL(gpufreq_set_mfgsys_config);

int gpufreq_mssv_commit(unsigned int target, unsigned int val)
{
	GPUFREQ_UNREFERENCED(target);
	GPUFREQ_UNREFERENCED(val);
	return GPUFREQ_EINVAL;
}

/**
 * ===============================================
 * Internal Helpers & A15 IPI Transport
 * ===============================================
 */
static int gpufreq_ipi_to_gpueb(struct a15_gpufreq_ipi_data data)
{
	int ret;

	BUILD_BUG_ON(sizeof(struct a15_gpufreq_ipi_data) != 32);
	BUILD_BUG_ON(offsetof(struct a15_gpufreq_shared_status, opp_num_gpu) != 0x08);
	BUILD_BUG_ON(offsetof(struct a15_gpufreq_shared_status, power_control) != 0x60);
	BUILD_BUG_ON(offsetof(struct a15_gpufreq_shared_status, dvfs_state) != 0x64);
	BUILD_BUG_ON(offsetof(struct a15_gpufreq_shared_status, power_count) != 0x6c);

	if (data.cmd_id < 0 || data.cmd_id >= A15_CMD_NUM) {
		GPUFREQ_LOGE("invalid A15 gpufreq IPI cmd: %d", data.cmd_id);
		return GPUFREQ_EINVAL;
	}

	ret = mtk_ipi_send_compl(get_gpueb_ipidev(), g_ipi_channel, IPI_SEND_POLLING,
		(void *)&data, A15_GPUFREQ_IPI_DATA_LEN, A15_GPUFREQ_IPI_TIMEOUT_MS);
	if (unlikely(ret != IPI_ACTION_DONE)) {
		GPUFREQ_LOGE("A15 IPI failed ch=%d cmd=%s(%d) ret=%d",
			g_ipi_channel, a15_ipi_cmd_name[data.cmd_id], data.cmd_id, ret);
		return GPUFREQ_EINVAL;
	}

	return GPUFREQ_SUCCESS;
}

static int gpufreq_validate_target(unsigned int *target)
{
	if (*target >= TARGET_INVALID || (*target == TARGET_STACK && !g_dual_buck)) {
		GPUFREQ_LOGE("invalid OPP target: %d (EINVAL)", *target);
		return GPUFREQ_EINVAL;
	}

	if (*target == TARGET_DEFAULT)
		*target = g_dual_buck ? TARGET_STACK : TARGET_GPU;

	return GPUFREQ_SUCCESS;
}

static void gpufreq_dump_external_status(char *log_buf, int *log_len, int log_size)
{
	if (gpufreq_fp && gpufreq_fp->dump_external_status)
		gpufreq_fp->dump_external_status(log_buf, log_len, log_size);
}

static void gpufreq_dump_internal_status(char *log_buf, int *log_len, int log_size)
{
	unsigned long flags;

	if (gpufreq_fp && gpufreq_fp->dump_internal_status) {
		if (g_abort_state) {
			gpufreq_fp->dump_internal_status(log_buf, log_len, log_size);
		} else {
			raw_spin_lock_irqsave(&gpufreq_power_lock, flags);
			gpufreq_fp->dump_internal_status(log_buf, log_len, log_size);
			raw_spin_unlock_irqrestore(&gpufreq_power_lock, flags);
		}
	}
}

static void gpufreq_dump_shared_status(char *log_buf, int *log_len, int log_size)
{
	if (gpufreq_fp && gpufreq_fp->dump_shared_status)
		gpufreq_fp->dump_shared_status(log_buf, log_len, log_size);
}

#if IS_ENABLED(CONFIG_DEVAPC_ARCH_MULTI)
static bool gpufreq_devapc_vio_callback(void)
{
	return GPU_PWR_ON;
}

static bool gpufreq_bus_tracker_vio_callback(int slave_type)
{
	GPUFREQ_UNREFERENCED(slave_type);
	if (gpufreq_fp && gpufreq_fp->bus_tracker_vio_handler)
		return gpufreq_fp->bus_tracker_vio_handler();
	return false;
}
#endif

static void gpufreq_init_external_callback(void)
{
#if IS_ENABLED(CONFIG_MTK_PBM)
	struct pbm_gpu_callback_table pbm_cb = {
		.get_max_pb = gpufreq_get_max_power,
		.get_min_pb = gpufreq_get_min_power,
		.get_cur_pb = gpufreq_get_cur_power,
		.get_cur_vol = gpufreq_get_cur_volt,
		.set_limit = gpufreq_set_limit,
	};
#endif

	mtk_get_gpu_limit_index_fp = gpufreq_get_cur_limit_idx;
	mtk_get_gpu_limiter_fp     = gpufreq_get_cur_limiter;
	mtk_get_gpu_cur_freq_fp    = gpufreq_get_cur_freq;
	mtk_get_gpu_cur_oppidx_fp  = gpufreq_get_cur_oppidx;

#if IS_ENABLED(CONFIG_MTK_PBM)
	register_pbm_gpu_notify(&pbm_cb);
#endif
#if IS_ENABLED(CONFIG_DEVAPC_ARCH_MULTI)
	register_devapc_power_callback(&devapc_cb_gpu);
	register_devapc_power_callback(&devapc_cb_gpu1);
	register_devapc_exception_callback(&bus_tracker_cb);
#endif
}

void gpufreq_register_gpufreq_fp(struct gpufreq_platform_fp *platform_fp)
{
	if (!platform_fp) {
		GPUFREQ_LOGE("null gpufreq platform function pointer (EINVAL)");
		return;
	}

	gpufreq_fp = platform_fp;
	if (gpufreq_fp && gpufreq_fp->set_shared_status)
		gpufreq_fp->set_shared_status(g_shared_status);
}
EXPORT_SYMBOL(gpufreq_register_gpufreq_fp);

void gpufreq_register_gpuppm_fp(struct gpuppm_platform_fp *platform_fp)
{
	if (!platform_fp) {
		GPUFREQ_LOGE("null gpuppm platform function pointer (EINVAL)");
		return;
	}

	gpuppm_fp = platform_fp;
	if (gpuppm_fp && gpuppm_fp->set_shared_status)
		gpuppm_fp->set_shared_status(g_shared_status);

	gpufreq_init_external_callback();
	gpufreq_debug_init(g_dual_buck, g_gpueb_support, g_shared_status);

	g_gpufreq_platform_ready = true;
	GPUFREQ_LOGI("gpufreq platform+gpuppm ready (A15 bridge mode)");
}
EXPORT_SYMBOL(gpufreq_register_gpuppm_fp);

static int gpufreq_gpueb_init(void)
{
	struct a15_gpufreq_ipi_data send_msg = {};
	phys_addr_t shared_mem_pa = 0, shared_mem_va = 0, shared_mem_size = 0;
	phys_addr_t status_pa, debug_pa;
	unsigned int status_sz, debug_sz;
	unsigned long flags;
	int opp_num, count, ret = GPUFREQ_SUCCESS;

	if (!get_gpueb_ipidev()) {
		GPUFREQ_LOGI("gpueb ipidev not ready yet, deferring");
		return -EPROBE_DEFER;
	}

	g_ipi_channel = gpueb_get_send_PIN_ID_by_name("IPI_ID_GPUFREQ");
	if (unlikely(g_ipi_channel < 0)) {
		GPUFREQ_LOGI("IPI_ID_GPUFREQ not ready yet (%d), deferring", g_ipi_channel);
		return -EPROBE_DEFER;
	}

	/* Preferred: get MEM_ID_GPUFREQ from mtk_gpueb reserved mem manager */
	shared_mem_va   = gpueb_get_reserve_mem_virt_by_name("MEM_ID_GPUFREQ");
	shared_mem_pa   = gpueb_get_reserve_mem_phys_by_name("MEM_ID_GPUFREQ");
	shared_mem_size = gpueb_get_reserve_mem_size_by_name("MEM_ID_GPUFREQ");

	/* Fallback: map directly from DT mediatek,gpueb node */
	if (!shared_mem_va || !shared_mem_pa || shared_mem_size < (A15_GPUFREQ_STATUS_MEM_SZ + A15_GPUFREQ_DEBUG_MEM_SZ)) {
		struct device_node *of_gpueb = of_find_compatible_node(NULL, NULL, "mediatek,gpueb");
		u64 dt_pa = 0, dt_sz = 0;
		u32 tbl_sz = 0;

		if (!of_gpueb) {
			GPUFREQ_LOGE("fail to find mediatek,gpueb node");
			return -EPROBE_DEFER;
		}
		of_property_read_u64(of_gpueb, "gpueb_mem_addr", &dt_pa);
		of_property_read_u64(of_gpueb, "gpueb_mem_size", &dt_sz);
		of_property_read_u32_index(of_gpueb, "gpueb-mem-table", GPUFREQ_MEM_TABLE_IDX, &tbl_sz);
		if (!dt_pa || !dt_sz) {
			GPUFREQ_LOGE("gpueb_mem_addr/size missing in DT");
			return GPUFREQ_ENOENT;
		}
		shared_mem_pa = (phys_addr_t)dt_pa;
		shared_mem_size = tbl_sz ? tbl_sz : 0x1000;
		shared_mem_va = (phys_addr_t)(uintptr_t)ioremap_wc(shared_mem_pa, shared_mem_size);
		if (!shared_mem_va) {
			GPUFREQ_LOGE("ioremap_wc(0x%llx, 0x%llx) failed",
				(unsigned long long)shared_mem_pa, (unsigned long long)shared_mem_size);
			return GPUFREQ_ENOMEM;
		}
	}

	g_shared_mem_pa = shared_mem_pa;
	g_a15_status    = (volatile struct a15_gpufreq_shared_status *)(uintptr_t)shared_mem_va;
	g_a15_debug_va  = (void *)(uintptr_t)(shared_mem_va + A15_GPUFREQ_STATUS_MEM_SZ);

	status_pa = shared_mem_pa;
	status_sz = A15_GPUFREQ_STATUS_MEM_SZ;
	debug_pa  = shared_mem_pa + A15_GPUFREQ_STATUS_MEM_SZ;
	debug_sz  = A15_GPUFREQ_DEBUG_MEM_SZ;

	memset((void *)(uintptr_t)shared_mem_va, 0, status_sz + debug_sz);

	mtk_ipi_register(get_gpueb_ipidev(), g_ipi_channel, NULL, NULL, (void *)&g_a15_recv_msg);

	/* 1. Handshake shared memory with A15 GPUEB */
	raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
	send_msg.cmd_id = A15_CMD_INIT_SHARED_MEM;
	send_msg.u.addr.status_base = status_pa;
	send_msg.u.addr.status_size = status_sz;
	send_msg.u.addr.debug_base  = debug_pa;
	send_msg.u.addr.debug_size  = debug_sz;
	ret = gpufreq_ipi_to_gpueb(send_msg);
	raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);

	if (unlikely(ret)) {
		GPUFREQ_LOGE("A15 CMD_INIT_SHARED_MEM failed (%d)", ret);
		return ret;
	}

	gpufreq_sync_shadow_from_a15();
	opp_num = g_a16_shadow_status.opp_num_gpu;

	/* 2. Fetch working OPP table from A15 GPUEB into A16 shadow status */
	if (opp_num > 0) {
		count = (opp_num > GPUFREQ_MAX_OPP_NUM) ? GPUFREQ_MAX_OPP_NUM : opp_num;

		memset(&send_msg, 0, sizeof(send_msg));
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_GET_WORKING_TABLE;
		send_msg.target = TARGET_GPU;
		if (!gpufreq_ipi_to_gpueb(send_msg)) {
			memcpy(g_a16_shadow_status.working_table_gpu,
				g_a15_debug_va,
				count * sizeof(struct gpufreq_opp_info));
		}
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);

		/* Also fetch signed table (best-effort) */
		memset(&send_msg, 0, sizeof(send_msg));
		raw_spin_lock_irqsave(&gpufreq_ipi_lock, flags);
		send_msg.cmd_id = A15_CMD_GET_SIGNED_TABLE;
		send_msg.target = TARGET_GPU;
		if (!gpufreq_ipi_to_gpueb(send_msg)) {
			memcpy(g_a16_shadow_status.signed_table_gpu,
				g_a15_debug_va,
				count * sizeof(struct gpufreq_opp_info));
			g_a16_shadow_status.signed_opp_num_gpu = count;
		}
		raw_spin_unlock_irqrestore(&gpufreq_ipi_lock, flags);
	}

	GPUFREQ_LOGI("A15 GPUEB bridge ready! ch=%d pa=0x%llx opp_num=%d cur_idx=%d freq=%u volt=%u pwr_ctrl=%u pwr_cnt=%d opp0=%u/%u",
		g_ipi_channel, (unsigned long long)shared_mem_pa,
		g_a16_shadow_status.opp_num_gpu,
		g_a16_shadow_status.cur_oppidx_gpu,
		g_a16_shadow_status.cur_fgpu,
		g_a16_shadow_status.cur_vgpu,
		g_a16_shadow_status.power_control,
		g_a16_shadow_status.power_count,
		g_a16_shadow_status.working_table_gpu[0].freq,
		g_a16_shadow_status.working_table_gpu[0].volt);

	return GPUFREQ_SUCCESS;
}

static int gpufreq_wrapper_pdrv_probe(struct platform_device *pdev)
{
	struct device_node *of_wrapper = pdev->dev.of_node;
	int ret = GPUFREQ_SUCCESS;

	GPUFREQ_LOGI("start to probe gpufreq wrapper driver (A15 GPUEB bridge)");

	if (unlikely(!of_wrapper)) {
		GPUFREQ_LOGE("fail to find gpufreq wrapper of_node, treat as bringup");
		g_gpufreq_bringup = true;
		return 0;
	}

	of_property_read_u32(of_wrapper, "dual-buck", &g_dual_buck);
	of_property_read_u32(of_wrapper, "gpueb-support", &g_gpueb_support);
	of_property_read_u32(of_wrapper, "gpufreq-bringup", &g_gpufreq_bringup);

	raw_spin_lock_init(&gpufreq_ipi_lock);
	raw_spin_lock_init(&gpufreq_power_lock);

	if (g_gpufreq_bringup) {
		GPUFREQ_LOGI("skip gpufreq wrapper driver probe when bringup");
		return 0;
	}

	if (g_gpueb_support) {
		ret = gpufreq_gpueb_init();
		if (unlikely(ret)) {
			GPUFREQ_LOGE("fail to init A15 gpueb ipi/shmem (%d)", ret);
			return ret;
		}
	}

	g_gpufreq_wrapper_ready = true;
	GPUFREQ_LOGI("gpufreq wrapper probe done (A15 bridge), dual_buck=%u, gpueb=%u",
		g_dual_buck, g_gpueb_support);

	return 0;
}

static int __init gpufreq_wrapper_init(void)
{
	int ret;

	GPUFREQ_LOGI("start to init gpufreq wrapper driver (A15 GPUEB bridge)");
	ret = platform_driver_register(&g_gpufreq_wrapper_pdrv);
	if (unlikely(ret))
		GPUFREQ_LOGE("fail to register gpufreq wrapper driver (%d)", ret);

	return ret;
}

static void __exit gpufreq_wrapper_exit(void)
{
	platform_driver_unregister(&g_gpufreq_wrapper_pdrv);
}

module_init(gpufreq_wrapper_init);
module_exit(gpufreq_wrapper_exit);

MODULE_DEVICE_TABLE(of, g_gpufreq_wrapper_of_match);
MODULE_DESCRIPTION("MediaTek GPU-DVFS wrapper driver (A15 GPUEB bridge)");
MODULE_LICENSE("GPL");
