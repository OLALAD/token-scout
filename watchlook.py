"""watchlook.py (read-only): newest normal alerts and every HIGH RISK WATCH coin, with real chart peak and live price."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
GT = {"solana": "solana", "eth": "eth", "ethereum": "eth", "bsc": "bsc", "base": "base"}
H = {"Accept": "application/json;version=20230302"}
items = [("ALERT", *r) for r in db.execute("SELECT chain,pool,symbol,'' ,sent_at,price_usd,fdv FROM momentum_alerts WHERE sent_at>? ORDER BY sent_at", (now-20*3600,))]
try: items += [("WATCH", *r) for r in db.execute("SELECT chain,pool,symbol,reason,sent_at,price_usd,fdv FROM watch_alerts ORDER BY sent_at")]
except Exception as e: print("no watch table", e)
for kind, ch, pool, sym, reason, sent, p0, fdv in items:
    if not p0: continue
    px = lq = mc = None
    try:
        js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=25).json().get("pairs") or []
        if js: px = float(js[0].get("priceUsd") or 0); lq = (js[0].get("liquidity") or {}).get("usd") or 0; mc = js[0].get("marketCap") or js[0].get("fdv")
    except Exception: pass
    hi = t_hi = None
    for attempt in range(2):
        time.sleep(8)
        try:
            r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{GT.get(ch, ch)}/pools/{pool}/ohlcv/minute?aggregate=5&limit=576", headers=H, timeout=25)
            if r.status_code == 200:
                cs = [c for c in r.json()["data"]["attributes"]["ohlcv_list"] if c[0] >= sent - 300]
                if cs:
                    b = max(cs, key=lambda c: c[2]); hi, t_hi = b[2], b[0]
                break
        except Exception: pass
        time.sleep(10)
    pk = f"peak {hi/p0:.2f}x after {max(0,(t_hi-sent)/60):.0f}min" if hi else "peak n/a"
    nw = f"now {px/p0:.2f}x liq ${lq/1000:.0f}k mcap ${(mc or 0)/1000:.0f}k" if px is not None else "no live data"
    print(f"{kind:5} {T(sent)} {sym[:10]:10} {reason or '':22} alerted at mcap ${(fdv or 0)/1000:.0f}k | {pk} | {nw}")
