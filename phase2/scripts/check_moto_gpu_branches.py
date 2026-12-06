#!/usr/bin/env python3
import urllib.request, json

def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'x6851b-port'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

repo = 'MotorolaMobilityLLC/vendor-mediatek-kernel_modules-gpu'
for ref in [
    'android-16-release-w1vo36.88-36-7',
    'android-15-release-v1td35h.83-20-5',
    'android-15-release-v1tds35h.83-20-5-5',
    'android-14-release-u1td34.94-12-7',
    'android-13-release-t3td33.16-13-5',
    'S-12-release-SOWS',
]:
    try:
        items = get_json(f'https://api.github.com/repos/{repo}/contents/gpu_rgx?ref={ref}')
        names = [it['name'] for it in items]
        print(f'{ref:40s} -> gpu_rgx: {names}')
    except Exception as e:
        print(f'{ref:40s} -> err: {e}')
