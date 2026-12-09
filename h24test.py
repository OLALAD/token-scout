"""h24test.py (read-only): for every coin that PASSED our first filters (last 6 days), how does it do by 24h change at first sight? Paper = sell at 1.5x or stop at -30% (price-check based, no fees). Older half vs newer half."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
now = time.time()
rows = []
for ch, pool, sym, t0, age, p0, h24, fdv, liq in db.execute("SELECT chain,pool,symbol,first_seen,age_h,price0,h24,fdv0,liq0 FROM candidates WHERE reason='passed' AND price0>1e-12 AND h24 IS NOT NULL AND first_seen>?", (now-6*86400,)):
    ps = [p for p in db.execute("SELECT price_usd, liquidity FROM candidate_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)).fetchall() if p[0] and p[0] > 1e-12]
    if len(ps) < 3 or max(p[0] for p in ps) / p0 > 100: continue
    out = None
    for price, lq in ps:
        x = 0.0 if (lq is not None and lq < 3000) else price / p0
        if x <= 0.7: out = 0.7; break
        if x >= 1.5: out = 1.5; break
    if out is None:
        price, lq = ps[-1]; out = 0.0 if (lq is not None and lq < 3000) else price / p0
    rows.append(dict(t=t0, h24=h24, age=age, peak=max(p[0] for p in ps) / p0, out=out, lm=(liq / fdv if liq and fdv else None)))
rows.sort(key=lambda r: r["t"]); half = len(rows) // 2
print(len(rows), "coins that passed the first filters, with price history; split at", time.strftime("%d %H:%M", time.gmtime(rows[half]["t"] + 3600)) if rows else "")
cuts = [(-100, 0), (0, 50), (50, 100), (100, 200), (200, 500), (500, 1000), (1000, 1e9)]
for title, sel in (("ALL AGES", lambda r: True), ("2 HOURS OR OLDER", lambda r: r["age"] is not None and r["age"] >= 2)):
    print("\n" + title + "\n24h change at first sight | older half: n, reach1.5x, paper | newer half: n, reach1.5x, paper | all: n, paper")
    for lo, hi in cuts:
        def g(part): return [r for r in part if sel(r) and lo <= r["h24"] < hi]
        def f(part):
            x = g(part)
            return f"{len(x):3d} {100*sum(r['peak']>=1.5 for r in x)//len(x):3d}% {sum(r['out'] for r in x)/len(x):.2f}x" if len(x) >= 4 else f"{len(x):3d}   -     -  "
        a = g(rows)
        print(f"  {lo:>6g} to {hi:<7g} | {f(rows[:half])} | {f(rows[half:])} | {len(a):3d} {(sum(r['out'] for r in a)/len(a)) if a else 0:.2f}x")
