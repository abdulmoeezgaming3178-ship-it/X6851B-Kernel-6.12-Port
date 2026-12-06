#!/usr/bin/env python3
import os, re

V1 = "/mnt/c/Users/amv31/Downloads/X6851B-Kernel-6.12-Port/phase2/sources/mtk_vcodec_v1"

def patch_file(rel, fn):
    p = os.path.join(V1, rel)
    txt = open(p, "r").read()
    new = fn(txt)
    if new != txt:
        open(p, "w").write(new)
        print(f"patched {rel}")
    else:
        print(f"unchanged {rel}")

# 1. Replace &vcp_ipidev -> VCODEC_V1_VCP_IPIDEV() in vdec_vcp_if.c and venc_vcp_if.c
for rel in ["vdec/vdec_vcp_if.c", "venc/venc_vcp_if.c"]:
    patch_file(rel, lambda s: s.replace("&vcp_ipidev", "VCODEC_V1_VCP_IPIDEV()"))

# 2. Add "mediatek,vcodec-dec" / "mediatek,vcodec-enc" compatible & uniq-dom fallback
def patch_dec_drv(s):
    if '"mediatek,vcodec-dec"' not in s:
        s = s.replace(
            '{.compatible = "mediatek,mt6855-vcodec-dec",},',
            '{.compatible = "mediatek,mt6855-vcodec-dec",},\n\t{.compatible = "mediatek,vcodec-dec",},'
        )
    s = s.replace(
        'of_property_read_u32(pdev->dev.of_node, "mediatek,uniq_dom", &dev->is_uniq_dom)',
        '(of_property_read_u32(pdev->dev.of_node, "mediatek,uniq_dom", &dev->is_uniq_dom) && of_property_read_u32(pdev->dev.of_node, "mediatek,uniq-dom", &dev->is_uniq_dom))'
    )
    return s

def patch_enc_drv(s):
    if '"mediatek,vcodec-enc"' not in s:
        s = s.replace(
            '{.compatible = "mediatek,mt6855-vcodec-enc",},',
            '{.compatible = "mediatek,mt6855-vcodec-enc",},\n\t{.compatible = "mediatek,vcodec-enc",},'
        )
    s = s.replace(
        'of_property_read_u32(pdev->dev.of_node, "mediatek,uniq_dom", &dev->is_uniq_dom)',
        '(of_property_read_u32(pdev->dev.of_node, "mediatek,uniq_dom", &dev->is_uniq_dom) && of_property_read_u32(pdev->dev.of_node, "mediatek,uniq-dom", &dev->is_uniq_dom))'
    )
    return s

patch_file("mtk_vcodec_dec_drv.c", patch_dec_drv)
patch_file("mtk_vcodec_enc_drv.c", patch_enc_drv)

# 3. Add device_link_add for larbs in mtk_vcodec_dec_pm.c & mtk_vcodec_enc_pm.c
def patch_dec_pm(s):
    old = 'pm->larbvdecs[larb_index] = &pdev->dev;'
    add = (
        'pm->larbvdecs[larb_index] = &pdev->dev;\n'
        '\t\tdevice_link_add(&mtkdev->plat_dev->dev, pm->larbvdecs[larb_index],\n'
        '\t\t\t\tDL_FLAG_PM_RUNTIME | DL_FLAG_STATELESS);'
    )
    if 'DL_FLAG_PM_RUNTIME' not in s and old in s:
        s = s.replace(old, add, 1)
    return s

def patch_enc_pm(s):
    old = 'pm->larbvencs[larb_index] = &pdev->dev;'
    add = (
        'pm->larbvencs[larb_index] = &pdev->dev;\n'
        '\t\tdevice_link_add(&mtkdev->plat_dev->dev, pm->larbvencs[larb_index],\n'
        '\t\t\t\tDL_FLAG_PM_RUNTIME | DL_FLAG_STATELESS);'
    )
    if 'DL_FLAG_PM_RUNTIME' not in s and old in s:
        s = s.replace(old, add, 1)
    return s

patch_file("mtk_vcodec_dec_pm.c", patch_dec_pm)
patch_file("mtk_vcodec_enc_pm.c", patch_enc_pm)

# 4. Make mtk_vcodec_util.c and mtk_vcodec_intr.c private (no EXPORT_SYMBOL), sharing mtk_vcodec_vcp from stock mtk-vcodec-common.ko
def patch_util(s):
    # Strip EXPORT_SYMBOL / EXPORT_SYMBOL_GPL lines
    s = re.sub(r'^EXPORT_SYMBOL(?:_GPL)?\([^)]+\);\s*$', '', s, flags=re.M)
    # Remove duplicate extern vcp_get_reserve_mem_* declarations (already macro-mapped in compat_612)
    s = re.sub(r'^extern phys_addr_t vcp_get_reserve_mem_\w+\([^)]+\);\s*$', '', s, flags=re.M)
    # Use stock mtk-vcodec-common's mtk_vcodec_vcp so mtk-vcu sees VCP mode
    s = s.replace('int mtk_vcodec_vcp;\n', 'extern int mtk_vcodec_vcp;\n')
    # Also remove duplicate MODULE_LICENSE if present (dec_drv / enc_drv already have MODULE_LICENSE)
    s = re.sub(r'^MODULE_LICENSE\([^)]+\);\s*$', '', s, flags=re.M)
    return s

def patch_intr(s):
    s = re.sub(r'^EXPORT_SYMBOL(?:_GPL)?\([^)]+\);\s*$', '', s, flags=re.M)
    return s

patch_file("mtk_vcodec_util.c", patch_util)
patch_file("mtk_vcodec_intr.c", patch_intr)

# 5. Update v1/mtk_vcodec_dec_pm_plat.c & enc_pm_plat.c for dvfs-qos-ver=1 and mmdvfs-dvfsrc-vcore
def patch_dec_pm_plat(s):
    s = s.replace(
        'dev->vdec_reg = devm_regulator_get(&dev->plat_dev->dev,\n\t\t\t\t\t\t"dvfsrc-vcore");\n\tif (dev->vdec_reg == 0) {',
        'dev->vdec_reg = devm_regulator_get_optional(&dev->plat_dev->dev, "mmdvfs-dvfsrc-vcore");\n'
        '\tif (IS_ERR_OR_NULL(dev->vdec_reg))\n'
        '\t\tdev->vdec_reg = devm_regulator_get_optional(&dev->plat_dev->dev, "dvfsrc-vcore");\n'
        '\tif (IS_ERR_OR_NULL(dev->vdec_reg)) {\n'
        '\t\tdev->vdec_reg = NULL;'
    )
    old_bw = '''\t/* bw */
\tdev->vdec_port_cnt = of_property_count_u32_elems(pdev->dev.of_node,
\t\t\t\t"bandwidth-table") / bw_item_num;'''
    new_bw = '''\t/* bw (support both A15 2-tuple and A16 dvfs-qos-ver=1 3-tuple) */
\t{
\t\tu32 qos_ver = 0;
\t\tint eff_bw_item = bw_item_num;
\t\tint bw_type_off = 0, bw_val_off = 1;
\t\tif (!of_property_read_u32(pdev->dev.of_node, "dvfs-qos-ver", &qos_ver) && qos_ver >= 1) {
\t\t\teff_bw_item = 3;
\t\t\tbw_type_off = 1;
\t\t\tbw_val_off = 2;
\t\t}
\t\tdev->vdec_port_cnt = of_property_count_u32_elems(pdev->dev.of_node,
\t\t\t\t"bandwidth-table") / eff_bw_item;
\t\tif (dev->vdec_port_cnt > MTK_VDEC_PORT_NUM)
\t\t\tdev->vdec_port_cnt = MTK_VDEC_PORT_NUM;
\t\tif (!dev->vdec_port_cnt) {
\t\t\tmtk_v4l2_debug(0, "[VDEC] bandwidth table not exist");
\t\t\treturn false;
\t\t}
\t\tdev->vdec_port_bw = vzalloc(sizeof(struct vcodec_port_bw) * dev->vdec_port_cnt);
\t\tif (!dev->vdec_port_bw)
\t\t\treturn false;
\t\tfor (i = 0; i < dev->vdec_port_cnt; i++) {
\t\t\tu32 larb_id = 0;
\t\t\tif (eff_bw_item == 3)
\t\t\t\tof_property_read_u32_index(pdev->dev.of_node, "bandwidth-table",
\t\t\t\t\ti * eff_bw_item, &larb_id);
\t\t\tret = of_property_read_u32_index(pdev->dev.of_node, "bandwidth-table",
\t\t\t\ti * eff_bw_item + bw_type_off, (u32 *)&dev->vdec_port_bw[i].port_type);
\t\t\tif (ret)
\t\t\t\treturn false;
\t\t\tret = of_property_read_u32_index(pdev->dev.of_node, "bandwidth-table",
\t\t\t\ti * eff_bw_item + bw_val_off, &dev->vdec_port_bw[i].port_base_bw);
\t\t\tif (ret)
\t\t\t\treturn false;
\t\t\tif (eff_bw_item == 3) {
\t\t\t\tdev->vdec_port_bw[i].larb = larb_id;
\t\t\t\tif (i == dev->vdec_port_cnt - 1) {
\t\t\t\t\tdev->vdec_port_bw[i].port_type = VCODEC_PORT_LARB_SUM;
\t\t\t\t\tdev->vdec_port_bw[i].port_base_bw = 0;
\t\t\t\t}
\t\t\t} else if (dev->vdec_port_bw[i].port_type == VCODEC_PORT_LARB_SUM) {
\t\t\t\tdev->vdec_port_bw[i].larb = dev->vdec_port_bw[i].port_base_bw;
\t\t\t\tdev->vdec_port_bw[i].port_base_bw = 0;
\t\t\t\tif (i + 1 < dev->vdec_port_cnt)
\t\t\t\t\tdev->vdec_port_idx[++larb_cnt] = i + 1;
\t\t\t}
\t\t}
\t}
\tif (0) {
\tdev->vdec_port_cnt = 0;'''
    if 'eff_bw_item' not in s and old_bw in s:
        s = s.replace(old_bw, new_bw, 1)
        # Close the `if (0) {` block right before `#ifdef VDEC_PRINT_DTS_INFO`
        s = s.replace('#ifdef VDEC_PRINT_DTS_INFO', '\t}\n#ifdef VDEC_PRINT_DTS_INFO', 1)
    return s

def patch_enc_pm_plat(s):
    s = s.replace(
        'dev->venc_reg = devm_regulator_get(&dev->plat_dev->dev,\n\t\t\t\t\t\t"dvfsrc-vcore");\n\tif (dev->venc_reg == 0) {',
        'dev->venc_reg = devm_regulator_get_optional(&dev->plat_dev->dev, "mmdvfs-dvfsrc-vcore");\n'
        '\tif (IS_ERR_OR_NULL(dev->venc_reg))\n'
        '\t\tdev->venc_reg = devm_regulator_get_optional(&dev->plat_dev->dev, "dvfsrc-vcore");\n'
        '\tif (IS_ERR_OR_NULL(dev->venc_reg)) {\n'
        '\t\tdev->venc_reg = NULL;'
    )
    # Support 6-tuple throughput-table when dvfs-qos-ver >= 1
    s = s.replace(
        'const int tp_item_num = 4;',
        'int tp_item_num = 4;\n\tu32 qos_ver_tp = 0;\n\tif (!of_property_read_u32(dev->plat_dev->dev.of_node, "dvfs-qos-ver", &qos_ver_tp) && qos_ver_tp >= 1) tp_item_num = 6;'
    )
    old_bw = '''\t/* bw */
\tdev->venc_port_cnt = of_property_count_u32_elems(pdev->dev.of_node,
\t\t\t\t"bandwidth-table") / bw_item_num;'''
    new_bw = '''\t/* bw (support both A15 2-tuple and A16 dvfs-qos-ver=1 3-tuple) */
\t{
\t\tu32 qos_ver = 0;
\t\tint eff_bw_item = bw_item_num;
\t\tint bw_type_off = 0, bw_val_off = 1;
\t\tif (!of_property_read_u32(pdev->dev.of_node, "dvfs-qos-ver", &qos_ver) && qos_ver >= 1) {
\t\t\teff_bw_item = 3;
\t\t\tbw_type_off = 1;
\t\t\tbw_val_off = 2;
\t\t}
\t\tdev->venc_port_cnt = of_property_count_u32_elems(pdev->dev.of_node,
\t\t\t\t"bandwidth-table") / eff_bw_item;
\t\tif (dev->venc_port_cnt > MTK_VENC_PORT_NUM)
\t\t\tdev->venc_port_cnt = MTK_VENC_PORT_NUM;
\t\tif (!dev->venc_port_cnt) {
\t\t\tmtk_v4l2_debug(0, "[VENC] bandwidth table not exist");
\t\t\treturn false;
\t\t}
\t\tdev->venc_port_bw = vzalloc(sizeof(struct vcodec_port_bw) * dev->venc_port_cnt);
\t\tif (!dev->venc_port_bw)
\t\t\treturn false;
\t\tfor (i = 0; i < dev->venc_port_cnt; i++) {
\t\t\tu32 larb_id = 0;
\t\t\tif (eff_bw_item == 3)
\t\t\t\tof_property_read_u32_index(pdev->dev.of_node, "bandwidth-table",
\t\t\t\t\ti * eff_bw_item, &larb_id);
\t\t\tret = of_property_read_u32_index(pdev->dev.of_node, "bandwidth-table",
\t\t\t\ti * eff_bw_item + bw_type_off, (u32 *)&dev->venc_port_bw[i].port_type);
\t\t\tif (ret)
\t\t\t\treturn false;
\t\t\tret = of_property_read_u32_index(pdev->dev.of_node, "bandwidth-table",
\t\t\t\ti * eff_bw_item + bw_val_off, &dev->venc_port_bw[i].port_base_bw);
\t\t\tif (ret)
\t\t\t\treturn false;
\t\t\tif (eff_bw_item == 3) {
\t\t\t\tdev->venc_port_bw[i].larb = larb_id;
\t\t\t\tif (i == dev->venc_port_cnt - 1) {
\t\t\t\t\tdev->venc_port_bw[i].port_type = VCODEC_PORT_LARB_SUM;
\t\t\t\t\tdev->venc_port_bw[i].port_base_bw = 0;
\t\t\t\t}
\t\t\t} else if (dev->venc_port_bw[i].port_type == VCODEC_PORT_LARB_SUM) {
\t\t\t\tdev->venc_port_bw[i].larb = dev->venc_port_bw[i].port_base_bw;
\t\t\t\tdev->venc_port_bw[i].port_base_bw = 0;
\t\t\t\tif (i + 1 < dev->venc_port_cnt)
\t\t\t\t\tdev->venc_port_idx[++larb_cnt] = i + 1;
\t\t\t}
\t\t}
\t}
\tif (0) {
\tdev->venc_port_cnt = 0;'''
    if 'eff_bw_item' not in s and old_bw in s:
        s = s.replace(old_bw, new_bw, 1)
        s = s.replace('#ifdef VENC_PRINT_DTS_INFO', '\t}\n#ifdef VENC_PRINT_DTS_INFO', 1)
    return s

patch_file("v1/mtk_vcodec_dec_pm_plat.c", patch_dec_pm_plat)
patch_file("v1/mtk_vcodec_enc_pm_plat.c", patch_enc_pm_plat)
