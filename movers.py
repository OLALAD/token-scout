"""movers.py (read-only): strongest movers right now per chain (GeckoTerminal trending + top volume pools), whether the scanner's trending lists contain them, and which rule would stop each."""
import requests, time, re
H = {"accept": "application/json;version=20230302"}
NETS = {"solana": "solana", "base": "base", "bsc": "bsc", "eth": "eth"}
def get(url):
    for _ in range(3):
        r = requests.get(url, headers=H, timeout=25)
        if r.status_code == 429: time.sleep(30); continue
        time.sleep(8)
        return r.json().get("data", []) if r.ok else []
    return []
def f(x):
    try: return float(x)
    except Exception: return 0.0
now = time.time()
for net in NETS:
    tr = {}
    for dur in ("1h", "6h"):
        for p in get(f"https://api.geckoterminal.com/api/v2/networks/{net}/trending_pools?duration={dur}&page=1"): tr[p["id"]] = p
    vol = {}
    for sort in ("h24_volume_usd_desc", "h24_tx_count_desc"):
        for p in get(f"https://api.geckoterminal.com/api/v2/networks/{net}/pools?page=1&sort={sort}"): vol[p["id"]] = p
    allp = {**vol, **tr}
    rows = []
    for pid, p in allp.items():
        a = p["attributes"]; pc = a.get("price_change_percentage") or {}
        try:
            age = (now - time.mktime(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600 + 0  # UTC-ish
        except Exception: age = -1
        t1 = (a.get("transactions") or {}).get("h1") or {}
        fdv = f(a.get("fdv_usd")) or f(a.get("market_cap_usd")); liq = f(a.get("reserve_in_usd"))
        rows.append((f(pc.get("h1")), a["name"], pid in tr, age, fdv, liq, f(pc.get("h6")), f(pc.get("h24")), t1.get("buyers") or 0, (t1.get("buys") or 0) + (t1.get("sells") or 0), f((a.get("volume_usd") or {}).get("h1"))))
    print(f"\n=== {net}: {len(tr)} in trending lists, {len(vol)} from top-volume lists, {len(vol.keys()-tr.keys())} only in top-volume")
    for h1, name, intr, age, fdv, liq, h6, h24, b, tr1, v1 in sorted(rows, reverse=True)[:12]:
        why = []
        if age < 1: why.append("age<1h")
        if age > 24 * 30: why.append("old")
        if not 20e3 <= fdv <= 50e6: why.append("mcap")
        if liq < 15e3: why.append("liq<15k")
        if tr1 < 40: why.append("trades<40")
        if b < 25: why.append("buyers<25")
        print(f"  {name[:22]:22} 1h {h1:+7.0f}% 6h {h6:+7.0f}% 24h {h24:+8.0f}% | ${fdv/1e3:,.0f}k liq ${liq/1e3:,.0f}k age {age:.1f}h buyers {b} trades {tr1} | {'in trending' if intr else 'NOT in trending'} | {', '.join(why) or 'passes basic rules'}")
