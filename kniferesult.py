"""kniferesult.py: how did coins skipped as 'falling knife' do afterwards (shadow tables)?"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
print("reasons in shadow:", db.execute("SELECT reason,COUNT(*) FROM shadow GROUP BY reason").fetchall())
rows = db.execute("SELECT chain,pool,symbol,first_seen,price_usd FROM shadow WHERE reason='falling knife' AND price_usd>0 ORDER BY first_seen").fetchall()
print(len(rows), "falling-knife skips")
for ch, pool, sym, t0, p0 in rows:
    ps = db.execute("SELECT ts,price_usd FROM shadow_prices WHERE chain=? AND pool=? AND ts>=? AND price_usd>1e-12 ORDER BY ts", (ch, pool, t0)).fetchall()
    if not ps: print(f"{sym[:10]:10} {ch:7} {T(t0)}  no later prices"); continue
    hi = max(p for _, p in ps)/p0; last = ps[-1][1]/p0
    print(f"{sym[:10]:10} {ch:7} {T(t0)}  best {hi:5.2f}x  last {last:5.2f}x  ({len(ps)} checks)")
