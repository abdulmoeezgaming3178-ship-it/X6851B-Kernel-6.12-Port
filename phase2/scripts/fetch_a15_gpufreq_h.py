#!/usr/bin/env python3
import urllib.request, json

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'x6851b-port'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read().decode('utf-8', 'replace')

# Check MotorolaMobilityLLC kernel-mtk repos for cancunf/devonf 5.10 gpufreq_v2.h
for repo, branch in [
    ('MotorolaMobilityLLC/kernel-mtk', 'android-15-release-v1tds35h.83-20-5-5'),
    ('MotorolaMobilityLLC/kernel-mtk', 'android-14-release-u1td34.94-12-7'),
    ('MotorolaMobilityLLC/kernel-mtk', 'S-12-release-SOWS'),
]:
    url = f'https://raw.githubusercontent.com/{repo}/{branch}/drivers/gpu/mediatek/gpufreq/v2/include/gpufreq_v2.h'
    try:
        txt = get(url)
        if 'struct gpufreq_shared_status' in txt:
            print(f'FOUND in {url} ({len(txt)} B)')
            start = txt.index('struct gpufreq_shared_status {')
            end = txt.index('};', start) + 2
            print(txt[start:end])
            break
    except Exception as e:
        print(f'{repo}@{branch}: {e}')
