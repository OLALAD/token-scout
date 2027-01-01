import requests, gtlimit
H = {"Accept": "application/json;version=20230302"}
for net in ("solana", "bsc"):
    for page in (1, 2):
        gtlimit.wait()
        r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{net}/dexes", headers=H, params={"page": page}, timeout=20)
        if r.status_code != 200: print(net, page, "status", r.status_code); continue
        print(net, page, [d["id"] for d in r.json().get("data", [])])
