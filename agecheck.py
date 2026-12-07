"""agecheck.py: for coins first rejected for age, what if we had entered at 30/40/50 min of age instead of 60?"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
rows = db.execute("SELECT chain,pool,symbol,first_seen,age_h,price0,fdv0,passed_at,reason FROM candidates WHERE reason='age' AND age_h IS NOT NULL AND age_h<1 AND price0>0 AND first_seen>?", (time.time()-4*86400,)).fetchall()
print("coins first rejected for age (under 1h old when first seen):", len(rows))
res = []
for ch, pool, sym, fs, age, p0, f0, pa, rs in rows:
    ps = db.execute("SELECT ts, price_usd, liquidity FROM candidate_prices WHERE chain=? AND pool=? AND price_usd>1e-12 AND liquidity>=3000 ORDER BY ts", (ch, pool)).fetchall()
    ps = [x for x in ps if x[0] >= fs]
    if not ps: continue
    born = fs - age*3600
    def at(minutes):
        t = born + minutes*60
        c = [x for x in ps if abs(x[0]-t) <= 6*60]
        return min(c, key=lambda x: abs(x[0]-t)) if c else None
    p60 = at(60)
    if not p60: continue
    last = ps[-1]
    row = {"sym": sym, "ch": ch, "alerted": bool(pa), "p": {m: at(m) for m in (30, 40, 50, 60)}, "last": last, "peak": max(x[1] for x in ps if x[0] >= born+60*60 - 360) if any(x[0] >= born+3240 for x in ps) else None}
    res.append(row)
print("with a price near the 60-minute mark:", len(res))
if 0: print("\nsym     alerted  px@40/px@60  px@30/px@60  peak-after-60/px@60  now/px@60  n_prices")
for r in []:
    p = r["p"]; b = p[60][1]
    f = lambda m: f"{p[m][1]/b:.2f}" if p[m] else " n/a"
    pk = f"{r['peak']/b:.2f}" if r["peak"] else " n/a"
    print(f"{r['sym'][:8]:8} {'yes' if r['alerted'] else 'no':7}  {f(40):>8}     {f(30):>8}        {pk:>8}         {r['last'][1]/b:.2f}")
def dead(r): return r["last"][1] / r["p"][60][1] < 0.3
print("\nof these, dead by the end (under 0.1x of the 60-min price):", sum(dead(r) for r in res), "of", len(res))
for m in (30, 40):
    v = [r for r in res if r["p"][m]]
    if v:
        import statistics as s
        cheap = [r["p"][m][1]/r["p"][60][1] for r in v]
        print(f"entry at {m} min: {len(v)} coins, median price vs 60-min price {s.median(cheap):.2f}x; of them dead later: {sum(dead(r) for r in v)}")

import statistics as st
r2=[r for r in res if r["p"][60]]
now=[r["last"][1]/r["p"][60][1] for r in r2]
print("coins with clean price data at ~60 min:", len(r2))
if now: print("price now vs price at 60 min: median %.2fx; fell below 0.3x: %d of %d; ended above 1.0x: %d" % (st.median(now), sum(x<0.3 for x in now), len(now), sum(x>1 for x in now)))
for m in (30,40,50):
    v=[r for r in r2 if r["p"][m]]
    if v:
        cheap=[r["p"][m][1]/r["p"][60][1] for r in v]
        end40=[r["last"][1]/r["p"][m][1] for r in v]
        print("enter at %d min: %d coins; price then vs at 60 min: median %.2fx; price now vs entry: median %.2fx, below 0.3x: %d, above 1.5x: %d" % (m,len(v),st.median(cheap),st.median(end40),sum(x<0.3 for x in end40),sum(x>1.5 for x in end40)))
