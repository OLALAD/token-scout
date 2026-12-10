"""sourcetest.py (read-only): would extra discovery sources have found coins the scanner (trending only) does not see? One live snapshot."""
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
for net in CH:
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/{net}/trending_pools?duration=1h&page=1"): from_gecko("gt_trending1h", net, p)
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/{net}/trending_pools?duration=6h&page=1"): from_gecko("gt_trending6h", net, p)
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/{net}/pools?page=1&sort=h24_tx_count_desc"): from_gecko("gt_top_tx", net, p)
    for p in gget(f"https://api.geckoterminal.com/api/v2/networks/{net}/new_pools?page=1"): from_gecko("gt_new_pools", net, p)
toks = {}
for name, url in (("ds_profiles", "https://api.dexscreener.com/token-profiles/latest/v1"), ("ds_boosts_latest", "https://api.dexscreener.com/token-boosts/latest/v1"), ("ds_boosts_top", "https://api.dexscreener.com/token-boosts/top/v1")):
    d = dget(url) or []
    n = 0
    for x in d:
        if x.get("chainId") in DS2OUR: toks.setdefault((x["chainId"], x["tokenAddress"]), set()).add(name); n += 1
    print(f"{name}: {len(d)} tokens listed, {n} on our 4 chains")
bych = {}
for (c, a), s in toks.items(): bych.setdefault(c, []).append((a, s))
for c, lst in bych.items():
    for i in range(0, len(lst), 30):
        chunk = lst[i:i + 30]; srcs = {a: s for a, s in chunk}
        d = dget(f"https://api.dexscreener.com/tokens/v1/{c}/" + ",".join(a for a, _ in chunk))
        for p in d or []:
            for s in srcs.get(p["baseToken"]["address"], []): from_ds(s, p)
def basic(e): return 1 <= e["age"] <= 24 * 30 and 20e3 <= e["fdv"] <= 50e6 and e["liq"] >= 15e3 and e["tr"] >= 40 and e["h1"] >= 5 and e["h24"] <= 1000
base = {k for k, e in pools.items() if e["src"] & {"gt_trending1h", "gt_trending6h"}}
print(f"\n{len(pools)} distinct pools; {len(base)} in the scanner's current source (GeckoTerminal trending 1h/6h)")
for s in sorted({s for e in pools.values() for s in e["src"]}):
    mine = {k for k, e in pools.items() if s in e["src"]}
    q = {k for k in mine if basic(pools[k])}
    new = {k for k in q if k not in base}
    print(f"  {s:18} pools {len(mine):3d} | pass basic rules {len(q):2d} | of those NOT in trending: {len(new)}")
print("\ncoins that pass the basic rules but are NOT in trending (what extra sources add):")
for k, e in sorted(pools.items(), key=lambda x: -x[1]["h1"]):
    if k not in base and basic(e): print(f"  {e['sym'][:20]:20} {k[0][:4]} ${e['fdv']/1e3:,.0f}k liq ${e['liq']/1e3:,.0f}k age {e['age']:.1f}h 1h {e['h1']:+.0f}% 24h {e['h24']:+.0f}% trades {e['tr']} | {','.join(sorted(e['src']))}")
