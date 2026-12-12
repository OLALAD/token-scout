"""ethsources.py (read-only): ETH only - would extra GeckoTerminal pages find small coins the trending list misses?"""
import requests, time
H = {"accept": "application/json;version=20230302"}
CH = {"solana": "solana", "base": "base", "bsc": "bsc", "eth": "ethereum"}
DS2OUR = {"solana": "solana", "base": "base", "bsc": "bsc", "ethereum": "eth"}
now = time.time()
def f(x):
    try: return float(x)
    except Exception: return 0.0
def gget(url):
    for _ in range(3):
        r = requests.get(url, headers=H, timeout=25)
        if r.status_code == 429: time.sleep(30); continue
        time.sleep(8); return r.json().get("data", []) if r.ok else []
    return []
def dget(url):
    r = requests.get(url, timeout=25); time.sleep(1.2)
    return r.json() if r.ok else None
pools = {}   # (net,pool) -> dict ; sources set
def add(src, net, pool, d):
    k = (net, pool); e = pools.setdefault(k, dict(d, src=set())); e["src"].add(src)
def from_gecko(src, net, p):
    a = p["attributes"]; pc = a.get("price_change_percentage") or {}; t = (a.get("transactions") or {}).get("h1") or {}
    try: age = (now - time.mktime(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
    except Exception: age = -1
    add(src, net, p["id"].split("_", 1)[-1], dict(sym=a["name"], age=age, fdv=f(a.get("fdv_usd")) or f(a.get("market_cap_usd")), liq=f(a.get("reserve_in_usd")), h1=f(pc.get("h1")), h24=f(pc.get("h24")), tr=(t.get("buys") or 0) + (t.get("sells") or 0)))
def from_ds(src, p):
    net = DS2OUR.get(p.get("chainId"))
    if not net: return
    t = (p.get("txns") or {}).get("h1") or {}; pc = p.get("priceChange") or {}
    age = (now - p["pairCreatedAt"] / 1000) / 3600 if p.get("pairCreatedAt") else -1
    add(src, net, p["pairAddress"], dict(sym=p["baseToken"]["symbol"], age=age, fdv=f(p.get("fdv")) or f(p.get("marketCap")), liq=f((p.get("liquidity") or {}).get("usd")), h1=f(pc.get("h1")), h24=f(pc.get("h24")), tr=(t.get("buys") or 0) + (t.get("sells") or 0)))
import sqlite3
for page in (1, 2, 3):
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/eth/trending_pools?duration=1h&page={page}"): from_gecko("gt_trending1h", "eth", p)
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/eth/trending_pools?duration=6h&page={page}"): from_gecko("gt_trending6h", "eth", p)
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/eth/pools?page={page}&sort=h24_tx_count_desc"): from_gecko("gt_top_tx", "eth", p)
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/eth/new_pools?page={page}"): from_gecko("gt_new_pools", "eth", p)
def basic(e): return 1 <= e["age"] <= 24 * 30 and 20e3 <= e["fdv"] <= 50e6 and e["liq"] >= 15e3 and e["tr"] >= 40 and e["h1"] >= 5 and e["h24"] <= 1000
base = {k for k, e in pools.items() if e["src"] & {"gt_trending1h", "gt_trending6h"}}
print(f"{len(pools)} distinct ETH pools; {len(base)} in trending pages 1-3 (scanner reads page 1 only)")
for s in sorted({s for e in pools.values() for s in e["src"]}):
    mine = {k for k, e in pools.items() if s in e["src"]}
    q = {k for k in mine if basic(pools[k])}
    print(f"  {s:14} pools {len(mine):3d} | pass basic rules {len(q):2d} | NOT in trending: {len({k for k in q if k not in base})}")
print("\nsmall coins ($20k-$5M) passing basic rules:")
for k, e in sorted(pools.items(), key=lambda kv: -kv[1]["h1"]):
    if basic(e) and e["fdv"] <= 5e6: print(f"  {e['sym'][:14]:14} mcap ${e['fdv']/1e3:,.0f}k liq ${e['liq']/1e3:,.0f}k age {e['age']:.0f}h 1h {e['h1']:+.0f}% 24h {e['h24']:+.0f}% | {','.join(sorted(e['src']))}")
