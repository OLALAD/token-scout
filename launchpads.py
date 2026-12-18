"""launchpads.py (read-only): which DEXes / launchpads appear in the newest pools on each chain (GeckoTerminal), and do launchpad pools show up?"""
import requests, time
from collections import Counter
H = {"Accept": "application/json;version=20230302"}
GT = "https://api.geckoterminal.com/api/v2"
for net in ("bsc", "solana", "eth", "base"):
    c = Counter(); ex = {}
    for pg in (1, 2):
        try:
            j = requests.get(f"{GT}/networks/{net}/new_pools", params={"page": pg}, headers=H, timeout=25).json()
        except Exception as e:
            print(net, "err", type(e).__name__); break
        for p in j.get("data", []):
            d = ((p.get("relationships") or {}).get("dex") or {}).get("data", {}).get("id", "?")
            c[d] += 1
            a = p["attributes"]
            ex.setdefault(d, (a.get("name"), a.get("reserve_in_usd"), a.get("fdv_usd")))
        time.sleep(3)
    print(f"== {net} new pools by dex:", dict(c.most_common()))
    for d, v in ex.items():
        if any(k in d for k in ("four", "flap", "pump", "bonk", "moon", "launch", "virtual", "zora", "clanker", "meme")): print("   launchpad-like:", d, v)
time.sleep(3)
try:
    j = requests.get(f"{GT}/networks/bsc/dexes", headers=H, timeout=25).json()
    print("bsc dexes with 'four'/'flap':", [d["id"] for d in j.get("data", []) if any(k in d["id"] for k in ("four", "flap", "meme"))])
except Exception as e: print("dexes err", type(e).__name__)
