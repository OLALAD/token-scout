"""skipgood.py (read-only): coins our rules skipped in the last 40h that are performing NOW (live DexScreener), with the real chart peak for the ones that are."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
GT = {"solana": "solana", "eth": "eth", "ethereum": "eth", "bsc": "bsc", "base": "base"}
H = {"Accept": "application/json;version=20230302"}
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
items = [(r[3], r[0], r[1], r[2], r[4], r[5], r[6]) for r in db.execute("SELECT chain,pool,symbol,reason,first_seen,price_usd,fdv FROM shadow WHERE first_seen>? AND price_usd>1e-12 AND reason NOT LIKE 'watch%'", (now-40*3600,))]
items += [("overextended", *r) for r in db.execute("SELECT chain,pool,symbol,first_seen,price0,fdv0 FROM candidates WHERE reason='overextended' AND first_seen>? AND price0>1e-12", (now-40*3600,))]
seen, uniq = set(), []
for it in sorted(items, key=lambda i: i[4]):
    k = (it[1], it[2])
    if k in seen: continue
    seen.add(k); uniq.append(it)
print(len(uniq), "unique skipped coins in the last 40h")
good, checked = [], 0
for reason, ch, pool, sym, t0, p0, fdv in uniq:
    try: js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=25).json().get("pairs") or []
    except Exception: js = []
    time.sleep(0.8)
    if not js: continue
    checked += 1
    p = js[0]; px = float(p.get("priceUsd") or 0); liq = (p.get("liquidity") or {}).get("usd") or 0
    x = px / p0
    if x >= 1.2 and liq >= 10000 and x < 500:
        good.append((reason, ch, pool, sym, t0, p0, fdv, x, liq, p.get("marketCap") or p.get("fdv"), p["baseToken"]["address"], (p.get("priceChange") or {})))
print(checked, "had live data;", len(good), "performing now (1.2x+ of the price when skipped, liquidity $10k+)\n")
for reason, ch, pool, sym, t0, p0, fdv, x, liq, mc, ca, pc in sorted(good, key=lambda g: -g[7]):
    hi = None
    time.sleep(8)
    try:
        r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{GT.get(ch, ch)}/pools/{pool}/ohlcv/minute?aggregate=5&limit=576", headers=H, timeout=25)
        if r.status_code == 200:
            cs = [c for c in r.json()["data"]["attributes"]["ohlcv_list"] if c[0] >= t0 - 300]
            if cs: hi = max(c[2] for c in cs)
    except Exception: pass
    print(f"{sym[:12]} ({ch[:3]}) skipped {T(t0)} for: {reason}")
    print(f"   mcap then ${(fdv or 0)/1000:.0f}k -> now ${(mc or 0)/1000:.0f}k | now {x:.2f}x" + (f", chart peak {hi/p0:.2f}x" if hi else "") + f" | liq ${liq/1000:.0f}k | 1h {pc.get('h1')}% 6h {pc.get('h6')}% 24h {pc.get('h24')}%")
    print(f"   CA: {ca}")
