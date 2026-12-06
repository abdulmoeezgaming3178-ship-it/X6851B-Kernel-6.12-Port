#!/usr/bin/env python3
"""Download drivers/tee/gud/510 + drivers/tee/gud/Makefile/Kconfig from MotorolaMobilityLLC/kernel-kernel_device_modules-6.12."""
import urllib.request, json, pathlib, base64

REPO = 'MotorolaMobilityLLC/kernel-kernel_device_modules-6.12'
REF  = 'android-16-release-w1vo36.88-36-7'
OUT  = pathlib.Path(r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\phase2\sources\gud_510')

def fetch_tree(remote_path, local_dir):
    url = f'https://api.github.com/repos/{REPO}/contents/{remote_path}?ref={REF}'
    req = urllib.request.Request(url, headers={'User-Agent': 'x6851b-port'})
    with urllib.request.urlopen(req, timeout=20) as r:
        items = json.loads(r.read().decode())
    local_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for item in items:
        if item['type'] == 'dir':
            count += fetch_tree(item['path'], local_dir / item['name'])
        elif item['type'] == 'file':
            dest = local_dir / item['name']
            if dest.exists() and dest.stat().st_size == item['size']:
                count += 1
                continue
            raw_url = item['download_url']
            rreq = urllib.request.Request(raw_url, headers={'User-Agent': 'x6851b-port'})
            with urllib.request.urlopen(rreq, timeout=20) as rr:
                dest.write_bytes(rr.read())
            count += 1
    return count

n = fetch_tree('drivers/tee/gud/510', OUT / '510')
print(f'Downloaded {n} files into {OUT / "510"}')

# Also check if __arm_smccc_smc is in Module.symvers.stock612
sv = pathlib.Path(r'C:\Users\amv31\Downloads\X6851B-Kernel-6.12-Port\phase2\Module.symvers.stock612').read_text()
for k in ['__arm_smccc_smc', 'arm_smccc_1_1_get_conduit', 'misc_register', 'kthread_create_on_node', 'cpumask_next']:
    hits = [l for l in sv.splitlines() if f'\t{k}\t' in l]
    print(f'  {k:28s}: {hits[0] if hits else "MISSING"}')
