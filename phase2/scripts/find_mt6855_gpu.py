#!/usr/bin/env python3
import urllib.request, json

def get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'x6851b-port'})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode())

repo = 'MotorolaMobilityLLC/vendor-mediatek-kernel_modules-gpu'
branches = get_json(f'https://api.github.com/repos/{repo}/branches?per_page=100')
print(f'Total branches (page 1): {len(branches)}')
for b in branches:
    name = b['name']
    if any(k in name.lower() for k in ('t1td', 'u1td', 'v1td', 'w1v', 't1tn', 'u1tn', 'v1tn', 'cancun', 'devon', '13', '14', '15', '16')):
        print('  branch:', name)

for ref in ['android-16-release-w1vo36.88-36-7', branches[0]['name']]:
    print(f'\n=== Root of {ref} ===')
    items = get_json(f'https://api.github.com/repos/{repo}/contents?ref={ref}')
    for it in items:
        print(' ', it['name'], f"({it['type']})")
        if it['name'] in ('gpu_rgx', 'mt6855', 'gpu_img'):
            sub = get_json(f"https://api.github.com/repos/{repo}/contents/{it['name']}?ref={ref}")
            for s in sub:
                print('    /', s['name'])
