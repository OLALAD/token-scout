import requests, gtlimit
H = {"Accept": "application/json;version=20230302"}
for net, dx in (("solana","raydium"),("solana","raydium-clmm"),("solana","meteora"),("solana","meteora-damm-v2"),("solana","orca"),("bsc","pancakeswap_v2"),("bsc","pancakeswap-v3-bsc")):
    for attempt in range(3):
        gtlimit.wait()
        r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{net}/dexes/{dx}/pools", headers=H, params={"sort": "h24_volume_usd_desc"}, timeout=20)
        if r.status_code != 429: break
    n = len(r.json().get("data", [])) if r.status_code == 200 else 0
    print(f"{net}/{dx}: status {r.status_code}, pools {n}")
