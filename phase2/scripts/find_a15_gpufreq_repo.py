#!/usr/bin/env python3
import urllib.request, json

def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'x6851b-port'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

# Check gpufreq/v2/include on kernel-mtk android-14-release-u1td34.94-12-7
for path in ['drivers/gpu/mediatek/gpufreq/v2/include', 'drivers/gpu/mediatek/gpufreq/v2']:
    try:
        items = get_json(f'https://api.github.com/repos/MotorolaMobilityLLC/kernel-mtk/contents/{path}?ref=android-14-release-u1td34.94-12-7')
        print(path, '->', [x['name'] for x in items])
    except Exception as e:
        print(path, 'err:', e)

# Also check ramabondanp/alps-kernel_device_modules or MotorolaMobilityLLC/kernel-mtk branches for S/T/U/V
for repo in ['MotorolaMobilityLLC/kernel-mtk', 'MotorolaMobilityLLC/kernel-kernel_device_modules-5.10']:
    try:
        bs = get_json(f'https://api.github.com/repos/{repo}/branches?per_page=100')
        print(repo, 'branches sample:', [b['name'] for b in bs if any(k in b['name'].lower() for k in ('v1td', 'u1td', 't3td', 'sows', '15', '14', '13', '12'))][:15])
    except Exception as e:
        print(repo, 'err:', e)
