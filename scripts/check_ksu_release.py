import urllib.request, json

for repo in ["tiann/KernelSU", "KernelSU-Next/KernelSU-Next"]:
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers={"User-Agent": "x6851b-port"})
        r = json.loads(urllib.request.urlopen(req, timeout=10).read().decode())
        print(f"=== {repo} : {r.get('tag_name')} ({r.get('published_at')}) ===")
        for a in r.get("assets", []):
            if any(k in a["name"].lower() for k in ("6.12", "ksud", "apk", "lkm", "android16", "x86_64")):
                print(f"  {a['name']:45s} {a['size']:>10,d}  {a['browser_download_url']}")
    except Exception as e:
        print(repo, "ERR:", e)
