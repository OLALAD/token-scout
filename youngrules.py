"""youngrules.py (read-only): test a few SIMPLE rules for letting young coins (<2h) through, on the 427-coin sample, with a train/test split (older half vs newer half) so we don't fool ourselves. Paper result = sell at 1.5x or stop at -30% (price-check based, no fees)."""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
now = time.time()
rows = []
for ch, pool, sym, t0, age, p0, fdv, liq, h1, h6, h24, vol1, b1, tr1 in db.execute(
        "SELECT chain,pool,symbol,first_seen,age_h,price0,fdv0,liq0,h1,h6,h24,vol1,buyers1,trades1 FROM candidates WHERE age_h IS NOT NULL AND age_h<2 AND price0>1e-12 AND fdv0>0 AND first_seen>?", (now-6*86400,)):
    ps = [p for p in db.execute("SELECT price_usd, liquidity FROM candidate_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)).fetchall() if p[0] and p[0] > 1e-12]
    if len(ps) < 3 or max(p[0] for p in ps) / p0 > 100: continue
    out = None
    for price, lq in ps:
        x = 0.0 if (lq is not None and lq < 3000) else price / p0
        if x <= 0.7: out = 0.7; break
        if x >= 1.5: out = 1.5; break
    if out is None:
        price, lq = ps[-1]; out = 0.0 if (lq is not None and lq < 3000) else price / p0
    rows.append(dict(t=t0, sym=sym, age=age, fdv=fdv, liq=liq, lm=(liq / fdv if liq else None), h1=h1, h24=h24, tr1=tr1,
                     avg=(vol1 / tr1 if vol1 and tr1 else None), peak=max(p[0] for p in ps) / p0, out=out, ch=ch))
rows = [r for r in rows if r["ch"] == "solana"]
rows.sort(key=lambda r: r["t"])
half = len(rows) // 2
def rep(name, f):
    for part, g0 in (("older half", rows[:half]), ("newer half", rows[half:]), ("all", rows)):
        g = [r for r in g0 if f(r)]
        if len(g) < 5: print(f"  {name:46} {part:10} n={len(g):3d} (too few)"); continue
        print(f"  {name:46} {part:10} n={len(g):3d} | reach 1.5x {100*sum(r['peak']>=1.5 for r in g)//len(g):3d}% | paper avg {sum(r['out'] for r in g)/len(g):.2f}x")
    print()
print(f"{len(rows)} Solana young coins; sorted by time, split at {time.strftime('%d %H:%M', time.gmtime(rows[half]['t'] + 3600))}\n(paper avg: 1.00x = break even)\n")
rep("everything", lambda r: True)
rep("liq>=15k", lambda r: r["liq"] and r["liq"] >= 15e3)
rep("liq>=15k, mcap 40k-400k", lambda r: r["liq"] and r["liq"] >= 15e3 and 40e3 <= r["fdv"] <= 400e3)
rep("+ liq/mcap 0.1-0.5 (not above mcap)", lambda r: r["liq"] and r["liq"] >= 15e3 and 40e3 <= r["fdv"] <= 400e3 and r["lm"] and 0.1 <= r["lm"] <= 0.5)
rep("+ age >= 0.5h", lambda r: r["liq"] and r["liq"] >= 15e3 and 40e3 <= r["fdv"] <= 400e3 and r["lm"] and 0.1 <= r["lm"] <= 0.5 and r["age"] >= 0.5)
rep("+ avg trade >= $15", lambda r: r["liq"] and r["liq"] >= 15e3 and 40e3 <= r["fdv"] <= 400e3 and r["lm"] and 0.1 <= r["lm"] <= 0.5 and r["age"] >= 0.5 and r["avg"] and r["avg"] >= 15)
rep("+ 24h gain under +1500%", lambda r: r["liq"] and r["liq"] >= 15e3 and 40e3 <= r["fdv"] <= 400e3 and r["lm"] and 0.1 <= r["lm"] <= 0.5 and r["age"] >= 0.5 and r["avg"] and r["avg"] >= 15 and (r["h24"] is None or r["h24"] < 1500))
