"""shadowrules.py (read-only): how did coins do that each rule blocked (shadow table), versus coins we sent? Paper rule sell 1.5x, stop -30%, rug = loss."""
import sqlite3, time, math
db = sqlite3.connect("tokens.db"); now = time.time()
import cleanprices
def sim(rows, p0):
    ps = [(t, p, l or 0) for t, p, l in rows if p]
    if not ps: return None
    for t, p, l in ps:
        if l < 3000: return 0.7 if p / p0 < 0.7 else min(p / p0, 1.5), False
        if p >= 1.5 * p0: return 1.5, False
        if p <= 0.7 * p0: return 0.7, False
    return min(ps[-1][1] / p0, 1.5), False
def peak2x(rows, p0):
    cl = cleanprices.clean_series(rows, p0); return max([p for _, p in cl] + [p0]) / p0 >= 2
by = {}
for ch, pool, sym, reason, fs, p0 in db.execute("select chain,pool,symbol,reason,first_seen,price_usd from shadow where price_usd>0 and first_seen<?", (now - 6 * 3600,)):
    rows = db.execute("select ts,price_usd,liquidity from shadow_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, fs)).fetchall()
    if len(rows) < 3: continue
    r = sim(rows, p0)
    if r is None: continue
    by.setdefault(reason, []).append((ch, r[0], peak2x(rows, p0), sym))
def line(name, g):
    n = len(g)
    if n < 5: print(f"  {name:34} n={n} (too few)"); return
    xs = [x[1] for x in g]; m = sum(xs) / n; sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    print(f"  {name:34} n={n:4d} | paper {m:.2f}x +/-{sd/math.sqrt(n):.2f} | hit 1.5x {100*sum(x>=1.5 for x in xs)//n}% | reached 2x {100*sum(x[2] for x in g)//n}%")
print("coins blocked or not sent by each rule (shadow log), settled 6h+; compare with sent coins ~0.98x +/-0.02 (alerts 0.95x, watch 1.00x)\n")
for reason, g in sorted(by.items(), key=lambda x: -len(x[1])): line(reason, g)
rw = [(k, v) for k, v in by.items() if "repeat" in k.lower()]
print("\nREPEAT WALLETS rule, by chain:")
for k, g in rw:
    for ch in ("solana", "eth", "bsc"): line(f"{k} / {ch}", [x for x in g if x[0] == ch])
    print("  recent examples:", ", ".join(f"{x[3]} ({x[1]:.2f}x)" for x in g[-8:]))
