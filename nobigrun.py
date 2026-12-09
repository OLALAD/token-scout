"""nobigrun.py (read-only): every coin the 24h rule ('no big run') has skipped, with real chart peak since the skip and live price now."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
GT = {"solana": "solana", "eth": "eth", "ethereum": "eth", "bsc": "bsc", "base": "base"}
H = {"Accept": "application/json;version=20230302"}
rows = db.execute("SELECT chain,pool,symbol,first_seen,price_usd,fdv,liq,score,risk FROM shadow WHERE reason='no big run' AND price_usd>0 ORDER BY first_seen").fetchall()
print(len(rows), "coins skipped by the 24h rule so far")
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
    print(f"{T(t0)} {sym[:10]:10} {ch[:3]} mcap {(fdv or 0)/1000:5.0f}k liq {(liq or 0)/1000:4.0f}k | peak {pk} | now {nw}")
