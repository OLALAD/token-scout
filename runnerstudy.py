"""runnerstudy.py (read-only): coins that went on to $1M+ market cap (at least 2x from first sight) vs the rest: what did they look like when the scanner FIRST saw them?"""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = []
for ch, pool, sym, t0, age, p0, fdv, liq, h1, h6, h24, vol1, b1, tr1, reason in db.execute(
        "SELECT chain,pool,symbol,first_seen,age_h,price0,fdv0,liq0,h1,h6,h24,vol1,buyers1,trades1,reason FROM candidates WHERE price0>1e-12 AND fdv0>5000 AND first_seen>?", (now-7*86400,)):
    ps = [p[0] for p in db.execute("SELECT price_usd FROM candidate_prices WHERE chain=? AND pool=? AND ts>=?", (ch, pool, t0)) if p[0] and p[0] > 1e-12]
    if len(ps) < 3: continue
    mult = max(ps) / p0
    if mult > 200: continue
    rows.append(dict(sym=sym, ch=ch, t=t0, age=age, fdv=fdv, liq=liq, lm=(liq / fdv if liq else None), h1=h1, h6=h6, h24=h24,
                     vf=(vol1 / fdv if vol1 else None), avg=(vol1 / tr1 if vol1 and tr1 else None), tr1=tr1, b1=b1,
                     mult=mult, peak_mc=fdv * mult, reason=reason))
run = [r for r in rows if r["peak_mc"] >= 1e6 and r["mult"] >= 2]
n = len(rows)
print(n, "coins with price history (last 7 days);", len(run), "reached $1M+ mcap and 2x+ from first sight (%.1f%%)" % (100 * len(run) / n if n else 0))
print("\nthe runners:")
for r in sorted(run, key=lambda r: -r["peak_mc"])[:20]:
    print(f"  {r['sym'][:10]:10} {r['ch'][:3]} first seen {T(r['t'])} at ${r['fdv']/1000:5.0f}k, age {r['age'] if r['age'] is None else round(r['age'],1)}h, liq/mcap {r['lm'] or 0:.2f}, 1h {r['h1'] or 0:+.0f}% 6h {r['h6'] or 0:+.0f}% | peak ${r['peak_mc']/1e6:.1f}M ({r['mult']:.1f}x) | scanner said: {r['reason']}")
def split(name, key, cuts):
    print("\n" + name + " : share that became runners (lift vs base)")
    base = len(run) / n if n else 0
    for lo, hi in cuts:
        g = [r for r in rows if r[key] is not None and lo <= r[key] < hi]
        if len(g) >= 6:
            k = sum(1 for r in g if r in run)
            print(f"  {lo:>9g} to {hi:<9g} n={len(g):4d} | runners {k:3d} ({100*k/len(g):4.1f}%, lift {k/len(g)/base if base else 0:.1f}x)")
split("age at first sight (h)", "age", [(0, .5), (.5, 1), (1, 2), (2, 6), (6, 24), (24, 1e9)])
split("market cap at first sight ($)", "fdv", [(0, 30e3), (30e3, 60e3), (60e3, 120e3), (120e3, 300e3), (300e3, 1e12)])
split("liquidity / market cap", "lm", [(0, .15), (.15, .3), (.3, .6), (.6, 1), (1, 100)])
split("1h price change at first sight (%)", "h1", [(-100, 0), (0, 25), (25, 75), (75, 200), (200, 1e9)])
split("1h volume / market cap", "vf", [(0, .1), (.1, .3), (.3, .8), (.8, 2), (2, 1e9)])
split("buyers in the last hour", "b1", [(0, 40), (40, 100), (100, 250), (250, 600), (600, 1e9)])
print("\nwhat the scanner did with the runners:", {k: sum(1 for r in run if r['reason'] == k) for k in set(r['reason'] for r in run)})
