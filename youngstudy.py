"""youngstudy.py (read-only): coins first seen under 2 hours old (the group the 'too young' rule blocks). Which numbers at first sight separate the ones that paid (peak 1.5x+) from the ones that did not?"""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
now = time.time()
rows = []
for ch, pool, sym, t0, age, p0, fdv, liq, h1, h6, h24, vol1, b1, tr1, reason in db.execute(
        "SELECT chain,pool,symbol,first_seen,age_h,price0,fdv0,liq0,h1,h6,h24,vol1,buyers1,trades1,reason FROM candidates WHERE age_h IS NOT NULL AND age_h<2 AND price0>1e-12 AND fdv0>0 AND first_seen>?", (now-6*86400,)):
    ps = db.execute("SELECT price_usd, liquidity FROM candidate_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)).fetchall()
    ps = [p for p in ps if p[0] and p[0] > 1e-12]
    if len(ps) < 3: continue
    peak = max(p[0] for p in ps) / p0
    last, lq = ps[-1]
    final = 0.0 if (lq is not None and lq < 3000) else last / p0
    if peak > 100: continue                         # tiny-pool price glitches
    rows.append(dict(sym=sym, ch=ch, age=age, fdv=fdv, liq=liq, lm=(liq / fdv if liq and fdv else None), h1=h1, h6=h6, h24=h24, vol1=vol1,
                     b1=b1, tr1=tr1, avg=(vol1 / tr1 if vol1 and tr1 else None), peak=peak, final=final, reason=reason))
n = len(rows)
good = lambda r: r["peak"] >= 1.5 and r["final"] >= 0.7        # paid AND did not collapse
print(n, "young coins with price history (first seen under 2h old, last 6 days)")
if n:
    print(f"base rates: peak>=1.5x {sum(r['peak']>=1.5 for r in rows)} ({100*sum(r['peak']>=1.5 for r in rows)//n}%) | peak>=2x {sum(r['peak']>=2 for r in rows)} | held (peak>=1.5 and last>=0.7x) {sum(good(r) for r in rows)} ({100*sum(good(r) for r in rows)//n}%) | dead {sum(r['final']<0.3 for r in rows)} ({100*sum(r['final']<0.3 for r in rows)//n}%)")
    print("by chain:", {c: sum(1 for r in rows if r['ch'] == c) for c in set(r['ch'] for r in rows)})
def split(name, key, cuts):
    print(f"\n{name}")
    for lo, hi in cuts:
        g = [r for r in rows if r[key] is not None and lo <= r[key] < hi]
        if len(g) >= 3:
            print(f"  {lo:>8g} to {hi:<8g} n={len(g):3d} | peak1.5x {100*sum(r['peak']>=1.5 for r in g)//len(g):3d}% | held {100*sum(good(r) for r in g)//len(g):3d}% | dead {100*sum(r['final']<0.3 for r in g)//len(g):3d}% | median peak {st.median(r['peak'] for r in g):.2f}x")
split("market cap at first sight ($)", "fdv", [(0, 40e3), (40e3, 80e3), (80e3, 150e3), (150e3, 400e3), (400e3, 1e12)])
split("liquidity / market cap", "lm", [(0, .1), (.1, .2), (.2, .4), (.4, 1), (1, 100)])
split("liquidity ($)", "liq", [(0, 15e3), (15e3, 30e3), (30e3, 60e3), (60e3, 1e12)])
split("last-hour gain at first sight (%)", "h1", [(-100, 10), (10, 50), (50, 150), (150, 1e9)])
split("24h gain at first sight (%)", "h24", [(-100, 100), (100, 400), (400, 1500), (1500, 1e9)])
split("coin age at first sight (hours)", "age", [(0, .5), (.5, 1), (1, 1.5), (1.5, 2)])
split("trades in the last hour", "tr1", [(0, 100), (100, 400), (400, 1500), (1500, 1e9)])
split("average trade size ($)", "avg", [(0, 5), (5, 15), (15, 40), (40, 1e9)])
print("\nwhat the scanner did with them:", {k: sum(1 for r in rows if r['reason'] == k) for k in set(r['reason'] for r in rows)})
