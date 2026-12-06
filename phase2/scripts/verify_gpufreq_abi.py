#!/usr/bin/env python3
"""Verify mtk_gpufreq_wrapper.ko ABI and exported CRCs against stock A16 Module.symvers.stock612."""
import os, sys, struct

BASE = r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port'
SYMVERS_PATH = os.path.join(BASE, 'phase2', 'Module.symvers.stock612')

sv = {}
for line in open(SYMVERS_PATH, encoding='utf-8'):
    p = line.strip().split('\t')
    if len(p) >= 2:
        sv[p[1]] = int(p[0], 16)

data = open(sys.argv[1], 'rb').read()
e_shoff = struct.unpack_from('<Q', data, 40)[0]
shent, shnum, shstrndx = struct.unpack_from('<HHH', data, 58)
shs = [struct.unpack_from('<IIQQQQIIQQ', data, e_shoff + i * shent) for i in range(shnum)]
st = data[shs[shstrndx][4]:shs[shstrndx][4] + shs[shstrndx][5]]
secs = {st[s[0]:st.find(b'\x00', s[0])].decode('ascii', 'replace'): s for s in shs}

print('this_module size:', secs['.gnu.linkonce.this_module'][5], '(expected 1600)')

# Imports
imports = {}
if '__versions' in secs:
    s = secs['__versions']
    for o in range(0, s[5], 64):
        c = struct.unpack_from('<I', data, s[4] + o)[0]
        n = data[s[4] + o + 8:s[4] + o + 64].split(b'\x00', 1)[0].decode('ascii', 'replace')
        if n: imports[n] = c
if '__version_ext_names' in secs:
    sn, sc = secs['__version_ext_names'], secs['__version_ext_crcs']
    nms = [x.decode('ascii', 'replace') for x in data[sn[4]:sn[4] + sn[5]].split(b'\x00') if x]
    crs = struct.unpack_from(f'<{sc[5]//4}I', data, sc[4])
    for n, c in zip(nms, crs): imports[n] = c

miss = [n for n in imports if n not in sv]
bad = [(n, imports[n], sv[n]) for n in imports if n in sv and sv[n] != imports[n]]
print(f'Imports: {len(imports)} total | {len(miss)} missing | {len(bad)} mismatch')
for n in miss: print('  MISSING IMPORT:', n)
for n, g, e in bad: print(f'  MISMATCH IMPORT: {n} got=0x{g:08x} exp=0x{e:08x}')

# Exports
exports = {}
symt = secs['.symtab']
strt = data[shs[symt[6]][4]:shs[symt[6]][4] + shs[symt[6]][5]]
for o in range(0, symt[5], symt[9]):
    st_name, st_info, st_other, st_shndx, st_value, st_size = struct.unpack_from('<IBBHQQ', data, symt[4] + o)
    if not st_name: continue
    nm = strt[st_name:strt.find(b'\x00', st_name)].decode('ascii', 'replace')
    if nm.startswith('__crc_'):
        if st_shndx == 0xfff1:
            exports[nm[6:]] = st_value & 0xffffffff
        elif 0 < st_shndx < len(shs):
            exports[nm[6:]] = struct.unpack_from('<I', data, shs[st_shndx][4] + st_value)[0]

required = [
    'ged_get_last_commit_idx_fp', 'ged_get_last_commit_stack_idx_fp', 'ged_get_last_commit_top_idx_fp',
    'ged_notify_dcs_fix_opp_fp', 'ged_notify_gpu_fix_freq_volt_fp', 'ged_notify_gpu_fix_opp_fp',
    'gpufreq_bringup', 'gpufreq_commit', 'gpufreq_driver_ready', 'gpufreq_dump_infra_status',
    'gpufreq_get_core_mask_table', 'gpufreq_get_core_num', 'gpufreq_get_cur_avg_freq',
    'gpufreq_get_cur_freq', 'gpufreq_get_cur_limit_idx', 'gpufreq_get_cur_limiter',
    'gpufreq_get_cur_oppidx', 'gpufreq_get_cur_out_freq', 'gpufreq_get_cur_temperature',
    'gpufreq_get_cur_volt', 'gpufreq_get_cur_vsram', 'gpufreq_get_dvfs_state',
    'gpufreq_get_dynamic_power', 'gpufreq_get_freq_by_idx', 'gpufreq_get_leakage_power',
    'gpufreq_get_opp_num', 'gpufreq_get_oppidx_by_freq', 'gpufreq_get_power_by_idx',
    'gpufreq_get_power_state', 'gpufreq_get_shader_present', 'gpufreq_get_working_table',
    'gpufreq_power_control', 'gpufreq_register_gpufreq_fp', 'gpufreq_register_gpuppm_fp',
    'gpufreq_set_limit', 'gpufreq_set_mfgsys_config',
]
ok_cnt = 0
for s in required:
    want = sv.get(s)
    got = exports.get(s)
    if got == want:
        ok_cnt += 1
    else:
        print(f'  EXPORT DIFF {s:35s}: got={("0x%08x"%got) if got is not None else "MISSING":10s} want=0x{want:08x}')
print(f'Required consumer exports matched: {ok_cnt}/{len(required)}')
