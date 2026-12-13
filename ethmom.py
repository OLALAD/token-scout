"""ethmom.py (read-only): ETH coins with momentum right now: GeckoTerminal trending 1h/6h (pages 1-2) + newest pools (page 1-2), ranked by 1h change with buyer/liquidity floors."""
import requests, time
H = {"Accept": "application/json;version=20230302"}
pools = {}
def grab(url, params, src):
    try:
        r = requests.get(url, params=params, headers=H, timeout=25)
        if r.status_code != 200: print("status", r.status_code, src); return
        for p in r.json().get("data", []):
            a = p["attributes"]; ad = a["address"]
            e = pools.setdefault(ad, {"a": a, "src": set()}); e["src"].add(src)
    except Exception as e: print("err", src, type(e).__name__)
    time.sleep(3)
B = "https://api.geckoterminal.com/api/v2/networks/eth"
for pg in (1, 2): grab(B + "/trending_pools", {"duration": "1h", "page": pg}, "trend1h")
for pg in (1, 2): grab(B + "/trending_pools", {"duration": "6h", "page": pg}, "trend6h")
for pg in (1, 2): grab(B + "/new_pools", {"page": pg}, "new")
num = lambda x: float(x) if x not in (None, "") else 0.0
rows = []
for ad, e in pools.items():
    a = e["a"]; t = (a.get("transactions") or {}).get("h1") or {}; pc = a.get("price_change_percentage") or {}
    liq = num(a.get("reserve_in_usd")); fdv = num(a.get("fdv_usd")) or num(a.get("market_cap_usd"))
    try: age = (time.time() - time.mktime(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S")) + time.timezone) / 3600
    except Exception: age = -1
    rows.append((num(pc.get("h1")), a["name"], fdv, liq, int(num(t.get("buyers"))), int(num(t.get("buys"))), int(num(t.get("sells"))), num(pc.get("h6")), num(pc.get("h24")), age, ad, ",".join(sorted(e["src"]))))
print("ETH pools read:", len(rows))
good = [r for r in rows if r[0] >= 5 and r[3] >= 15000 and r[4] >= 20 and r[2] <= 50e6 and r[5] >= r[6]]
for r in sorted(good, reverse=True)[:12]:
    print(f"{r[1][:22]:22} 1h {r[0]:+.0f}% 6h {r[7]:+.0f}% 24h {r[8]:+.0f}% | mcap ${r[2]/1e3:,.0f}k liq ${r[3]/1e3:,.0f}k | buyers {r[4]} buys/sells {r[5]}/{r[6]} | age {r[9]:.1f}h | {r[11]} | {r[10]}")
print("passing:", len(good))
