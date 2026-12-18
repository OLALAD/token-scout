"""radar6h.py (read-only): would a 6-hour minimum pool age have helped the ETH / BSC radars? Compares the first tradeable snapshot (liq>=15k, buyers>=50) by pool age."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
for tb, ch in (("eth_radar", "eth"), ("bsc_radar", "bsc")):
    try: db.execute(f"select 1 from {tb} limit 1")
    except Exception: print(tb, "none"); continue
    groups = {"under 6h": [], "6h or older": []}
    for pool in [r[0] for r in db.execute(f"select distinct pool from {tb}")]:
        s = db.execute(f"select ts,symbol,age_h,fdv,liq,buyers,price from {tb} where pool=? order by ts", (pool,)).fetchall()
        tr = [i for i, x in enumerate(s) if (x[4] or 0) >= 15000 and (x[5] or 0) >= 50 and x[6] and x[2] >= 0]
        if not tr: continue
        f = s[tr[0]]; after = s[tr[0]:]
        ok = [x for x in after if (x[4] or 0) >= 3000 and x[6]]
        peak = max((x[6] for x in ok), default=f[6]) / f[6]
        last = after[-1]; lastx = last[6] / f[6] if last[6] else 0
        dead = (last[4] or 0) < 3000
        g = "under 6h" if f[2] < 6 else "6h or older"
        c = db.execute("select min(first_seen) from candidates where chain=? and pool=?", (ch, pool)).fetchone()[0]
        lag = None if not c else (c - f[0]) / 60
        groups[g].append((f[1], f[2], f[3], peak, lastx, dead, lag))
    print(f"== {tb}")
    for g, rows in groups.items():
        n = len(rows)
        if not n: print(f"  {g}: 0 coins"); continue
        print(f"  {g}: {n} coins | peak 2x+: {sum(r[3]>=2 for r in rows)} ({100*sum(r[3]>=2 for r in rows)//n}%) | dead (liq<3k) now: {sum(r[5] for r in rows)} ({100*sum(r[5] for r in rows)//n}%) | median last/first {sorted(r[4] for r in rows)[n//2]:.2f}x")
        if g == "6h or older":
            for r in sorted(rows, key=lambda r: -r[3])[:8]: print(f"     {r[0][:14]:14} age {r[1]:.1f}h mcap ${(r[2] or 0)/1e3:,.0f}k peak {r[3]:.1f}x now {r[4]:.2f}x dead {r[5]} scanner lag {'never' if r[6] is None else '%.0f min' % r[6]}")
