"""skipreal.py (read-only): real chart peak + live price for coins our rules skipped in the last 46h. One row per coin (symbol+chain)."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
GT = {"solana": "solana", "eth": "eth", "ethereum": "eth", "bsc": "bsc", "base": "base"}
H = {"Accept": "application/json;version=20230302"}
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
items = []
for ch, pool, sym, reason, t0, p0 in db.execute("SELECT chain,pool,symbol,reason,first_seen,price_usd FROM shadow WHERE reason IN ('liquidity above market cap','risk above limit') AND first_seen>? AND price_usd>1e-12", (now-46*3600,)):
    items.append((reason, ch, pool, sym, t0, p0))
for ch, pool, sym, reason, t0, p0 in db.execute("SELECT chain,pool,symbol,reason,first_seen,price0 FROM candidates WHERE reason='overextended' AND first_seen>? AND price0>1e-12", (now-46*3600,)):
    items.append(("overextended", ch, pool, sym, t0, p0))
seen = set(); rows = []
for it in sorted(items, key=lambda i: i[4]):
    k = (it[1], it[3])
    if k in seen: continue
    seen.add(k); rows.append(it)
rows = rows[-60:]
print(len(items), "skips,", len(rows), "unique coins checked (newest 60)", flush=True)
res = []
for reason, ch, pool, sym, t0, p0 in rows:
    try:
        js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=25).json().get("pairs") or []
    except Exception: js = []
    if not js: print(f"{sym[:10]:10} no live data", flush=True); continue
    px = float(js[0].get("priceUsd") or 0); liq = (js[0].get("liquidity") or {}).get("usd") or 0
    hi = None
    for attempt in range(2):
        time.sleep(8)
        try:
            r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{GT.get(ch, ch)}/pools/{pool}/ohlcv/minute?aggregate=5&limit=576", headers=H, timeout=25)
            if r.status_code == 200:
                cs = [c for c in r.json()["data"]["attributes"]["ohlcv_list"] if c[0] >= t0 - 300]
                if cs: hi = max(c[2] for c in cs)
                break
        except Exception: pass
        time.sleep(10)
    now_x = px / p0
    peak_x = max(hi / p0, now_x) if hi else now_x
    res.append((reason, sym, ch, t0, peak_x, now_x, liq, hi is not None))
    print(f"{reason[:12]:12} {sym[:10]:10} {ch[:3]} {T(t0)} peak {peak_x:6.2f}x now {now_x:6.2f}x liq {liq/1000:5.0f}k {'' if hi else '(no chart)'}", flush=True)
print("\n=== SUMMARY by rule (peak = real chart high since skip; DEAD = now<0.3x or liq<3k; HOLDING = now>=1x and liq>=10k)")
for g in ("liquidity above market cap", "overextended", "risk above limit"):
    x = [r for r in res if r[0] == g]
    if not x: continue
    dead = sum(1 for r in x if r[5] < 0.3 or r[6] < 3000)
    hold = sum(1 for r in x if r[5] >= 1 and r[6] >= 10000)
    p15 = sum(1 for r in x if r[4] >= 1.5); p2 = sum(1 for r in x if r[4] >= 2)
    print(f"{g[:28]:28} n={len(x):3d} | peaked >=1.5x: {p15:3d}  >=2x: {p2:3d} | holding now: {hold:3d} | dead: {dead:3d}")
