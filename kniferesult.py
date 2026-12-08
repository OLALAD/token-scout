"""kniferesult.py (read-only): how did coins skipped as 'weak momentum' / 'falling knife' do afterwards?"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
for reason in ("falling knife", "weak momentum"):
    rows = db.execute("SELECT chain,pool,symbol,first_seen,price_usd FROM shadow WHERE reason=? AND price_usd>0 ORDER BY first_seen", (reason,)).fetchall()
    print("==", reason, len(rows), "coins")
    res = []
    for ch, pool, sym, t0, p0 in rows:
        ps = db.execute("SELECT price_usd FROM shadow_prices WHERE chain=? AND pool=? AND ts>=? AND price_usd>1e-12 ORDER BY ts", (ch, pool, t0)).fetchall()
        if not ps: continue
        hi = max(p[0] for p in ps)/p0; last = ps[-1][0]/p0
        res.append((sym, ch, t0, hi, last, len(ps)))
    for sym, ch, t0, hi, last, n in res[-25:]:
        print(f"{sym[:10]:10} {ch:7} {T(t0)}  best {hi:5.2f}x  last {last:5.2f}x  ({n} checks)")
    if res:
        print(f"{len(res)} with prices: {sum(1 for r in res if r[3]>=1.5)} reached 1.5x, {sum(1 for r in res if r[3]>=2)} reached 2x, {sum(1 for r in res if r[4]>=1)} ended above start")
