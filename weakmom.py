"""weakmom.py (read-only): coins blocked for 'weak momentum': how did they do, split by their 1-hour price change at the moment they were blocked? (1h change rebuilt from our own price tracking)"""
import sqlite3, time, math
db = sqlite3.connect("tokens.db"); now = time.time()
def sim(rows, p0):
    ps = [(t, p, l or 0) for t, p, l in rows if p]
    if not ps: return None
    for t, p, l in ps:
        if l < 3000: return 0.7 if p / p0 < 0.7 else min(p / p0, 1.5)
        if p >= 1.5 * p0: return 1.5
        if p <= 0.7 * p0: return 0.7
    return min(ps[-1][1] / p0, 1.5)
data = []; nohist = 0
for ch, pool, sym, fs, p0 in db.execute("select chain,pool,symbol,first_seen,price_usd from shadow where reason='weak momentum' and price_usd>0 and first_seen<?", (now - 6 * 3600,)):
    prev = db.execute("select price_usd from candidate_prices where chain=? and pool=? and ts<=? and ts>=? and price_usd>0 order by ts desc limit 1", (ch, pool, fs - 3600 + 300, fs - 3600 - 900)).fetchone()
    out = sim(db.execute("select ts,price_usd,liquidity from shadow_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, fs)).fetchall(), p0)
    if out is None: continue
    if not prev: nohist += 1; continue
    data.append((100 * (p0 / prev[0] - 1), out, ch, sym))
print(f"weak-momentum coins with outcome: {len(data) + nohist} | with a 1h price history: {len(data)} | without: {nohist}")
def line(name, g):
    n = len(g)
    if n < 4: print(f"  {name:20} n={n} (too few)"); return
    xs = [x[1] for x in g]; m = sum(xs) / n; sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    print(f"  {name:20} n={n:3d} | paper {m:.2f}x +/-{sd/math.sqrt(n):.2f} | hit 1.5x {100*sum(x>=1.5 for x in xs)//n}%")
print("\nby 1h change when blocked:")
for lo, hi, nm in ((-1e9, -20, "below -20%"), (-20, -5, "-20% to -5%"), (-5, 0, "-5% to 0%"), (0, 2, "0% to +2%"), (2, 5, "+2% to +5%"), (5, 1e9, "+5% or more")):
    line(nm, [x for x in data if lo <= x[0] < hi])
print("\nby chain:")
for c in ("solana", "eth", "bsc"): line(c, [x for x in data if x[2] == c])
if data:
    s = sorted(x[0] for x in data); print(f"\n1h change quartiles: {s[len(s)//4]:.0f}% / {s[len(s)//2]:.0f}% / {s[3*len(s)//4]:.0f}%")
