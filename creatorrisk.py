"""creatorrisk.py (read-only): every coin the 24h rule ('no big run') has skipped, with real chart peak since the skip and live price now."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
GT = {"solana": "solana", "eth": "eth", "ethereum": "eth", "bsc": "bsc", "base": "base"}
H = {"Accept": "application/json;version=20230302"}
rows = db.execute("SELECT chain,pool,symbol,first_seen,price_usd,fdv,liq,score,risk FROM shadow WHERE reason='creator risk' AND price_usd>0 ORDER BY first_seen DESC LIMIT 45").fetchall()
res = []
print(len(rows), "coins skipped by creator risk (newest 45)")
for ch, pool, sym, t0, p0, fdv, liq, score, risk in rows:
    px = lq = None
    try:
        js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=25).json().get("pairs") or []
        if js: px = float(js[0].get("priceUsd") or 0); lq = (js[0].get("liquidity") or {}).get("usd") or 0
    except Exception: pass
    hi = None; t_hi = None
    for attempt in range(2):
        time.sleep(8)
        try:
            r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{GT.get(ch, ch)}/pools/{pool}/ohlcv/minute?aggregate=5&limit=576", headers=H, timeout=25)
            if r.status_code == 200:
                cs = [c for c in r.json()["data"]["attributes"]["ohlcv_list"] if c[0] >= t0 - 300]
                if cs:
                    best = max(cs, key=lambda c: c[2]); hi = best[2]; t_hi = best[0]
                break
        except Exception: pass
        time.sleep(10)
    pk = f"{hi/p0:5.2f}x at +{(t_hi - t0)/60:.0f}min" if hi else "peak n/a"
    nw = f"{px/p0:5.2f}x liq {lq/1000:.0f}k" if px is not None and lq is not None else "no live data"
    res.append((hi / p0 if hi else None, (px / p0) if px is not None else None, lq))
    print(f"{T(t0)} {sym[:10]:10} {ch[:3]} mcap {(fdv or 0)/1000:5.0f}k liq {(liq or 0)/1000:4.0f}k | peak {pk} | now {nw}")

pk = [r for r in res if r[0] is not None]
print("\nSUMMARY of", len(res), "coins:")
print(" peaked 1.5x+:", sum(1 for r in pk if r[0] >= 1.5), "| peaked 2x+:", sum(1 for r in pk if r[0] >= 2), "| peak under 1.2x:", sum(1 for r in pk if r[0] < 1.2))
nw = [r for r in res if r[1] is not None]
print(" now: dead (under 0.3x or liq under 3k):", sum(1 for r in nw if r[1] < 0.3 or (r[2] or 0) < 3000), "| holding (>=1x, liq>=10k):", sum(1 for r in nw if r[1] >= 1 and (r[2] or 0) >= 10000), "| no live data:", len(res) - len(nw))
