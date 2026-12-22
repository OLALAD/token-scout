"""clusterlog.py (read-only): linked-wallet check results vs how the coin did."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600))
rows = db.execute("select chain,pool,symbol,ts,pct,linked,looked from cluster_log order by ts").fetchall()
print("cluster_log rows:", len(rows), "| distinct coins:", len({(r[0], r[1]) for r in rows}))
seen = {}
for ch, pool, sym, ts, pct, linked, looked in rows: seen.setdefault((ch, pool), (sym, ts, pct, linked, looked))
res = []
for (ch, pool), (sym, ts, pct, linked, looked) in seen.items():
    p0 = None
    for tb in ("alert_prices", "shadow_prices"):
        try:
            ps = [p for p in db.execute(f"select price_usd,liquidity from {tb} where chain=? and pool=? and ts>=? order by ts", (ch, pool, ts)) if p[0]]
        except Exception: ps = []
        if ps: break
    kind = "alert" if db.execute("select 1 from momentum_alerts where chain=? and pool=?", (ch, pool)).fetchone() else ("watch" if db.execute("select 1 from watch_alerts where chain=? and pool=?", (ch, pool)).fetchone() else "none")
    if ps:
        p0 = ps[0][0]; best = max(p[0] for p in ps if (p[1] or 0) >= 3000) / p0 if any((p[1] or 0) >= 3000 for p in ps) else 0
        last = ps[-1][0] / p0; res.append((sym, kind, pct, linked, looked, best, last, now - ts > 6*3600))
    print(f"  {T(ts)} {sym:12} {kind:5} linked {linked}/{looked} ({pct:.0f}% supply)" + (f" | best {best:.2f}x last {last:.2f}x" if p0 else " | no price data"))
print("\nsummary (coins with price data):", len(res))
for name, g in (("linked 0", [r for r in res if r[3] == 0]), ("linked 2+ / >=10% supply", [r for r in res if r[3] >= 2 or r[2] >= 10]), ("all", res)):
    n = len(g)
    if n: print(f"  {name:26} n={n:2d} | best>=1.5x {sum(r[5]>=1.5 for r in g)} | last<=0.3x {sum(r[6]<=0.3 for r in g)} | avg best {sum(r[5] for r in g)/n:.2f}x")
