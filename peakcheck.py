"""peakcheck.py: compare the peak our tracker recorded with the real peak on the 1-minute chart, for recent alerts."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
H = {"Accept": "application/json;version=20230302"}
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t))
for ch, pool, sym, sent, p0, fdv in db.execute("SELECT chain,pool,symbol,sent_at,price_usd,fdv FROM momentum_alerts WHERE sent_at>? ORDER BY sent_at", (time.time()-30*3600,)).fetchall():
    ps = [r[0] for r in db.execute("SELECT price_usd FROM alert_prices WHERE chain=? AND pool=? AND ts>? AND price_usd>1e-12", (ch, pool, sent))]
    tracked = max(ps)/p0 if ps else None
    time.sleep(8)
    r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000", headers=H, timeout=20)
    if r.status_code != 200:
        print(f"{sym}: chart status {r.status_code}, tracked peak {tracked and round(tracked,2)}x"); continue
    cs = [c for c in r.json()["data"]["attributes"]["ohlcv_list"] if c[0] >= sent - 60]
    if not cs: print(sym, "no candles"); continue
    top = max(cs, key=lambda c: c[2])
    print(f"{sym:10} alerted {T(sent)} UTC | tracker peak {tracked and round(tracked,2)}x ({len(ps)} samples) | real chart peak {top[2]/p0:.2f}x at {T(top[0])} UTC | chart covers {len(cs)} min")
