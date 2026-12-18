"""radartest.py (read-only): the Dec 18 pass/fail test for the ETH and BSC radars.
PASS needs 2+ coins that: at the radar's FIRST TRADEABLE snapshot (liq >= $15k, buyers >= 50) the scanner had not yet seen it (30+ min later or never), and from that snapshot the price later grew 2x+ (peak taken only while liq >= $3k).
(Dec 18, second change: only pools 6h or older count, and giants over $50M market cap are ignored, as the user decided on Dec 18. Dec 18 fix: a brand-new pool's very first snapshot is almost always tiny, so 'tradeable' is measured at the first snapshot that meets the floor, not the first row.)"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
for tb, ch in (("eth_radar", "eth"), ("bsc_radar", "bsc")):
    try: n, pools, t0 = db.execute(f"select count(*), count(distinct pool), min(ts) from {tb}").fetchone()
    except Exception as e: print(tb, "no data yet"); continue
    print(f"== {tb}: rows {n}, pools {pools}, since {T(t0) if t0 else '-'}")
    ok, grew = [], 0
    for pool in [r[0] for r in db.execute(f"select distinct pool from {tb}")]:
        s = db.execute(f"select ts,symbol,age_h,fdv,liq,h1,buyers,price from {tb} where pool=? order by ts", (pool,)).fetchall()
        tr = [i for i, x in enumerate(s) if (x[4] or 0) >= 15000 and (x[6] or 0) >= 50 and x[7] and (x[2] or 0) >= 6 and 0 < (x[3] or 0) <= 50e6]
        if not tr: continue
        f = s[tr[0]]; after = [x for x in s[tr[0]:] if (x[4] or 0) >= 3000 and x[7]]
        best = max(after, key=lambda x: x[7]); x = best[7] / f[7]
        if x < 2: continue
        grew += 1
        c = db.execute("select min(first_seen), reason from candidates where chain=? and pool=?", (ch, pool)).fetchone()
        lagmin = ((c[0] - f[0]) / 60) if c and c[0] else None
        early = lagmin is None or lagmin >= 30
        tag = "QUALIFIES" if early else "no"
        if early: ok.append(pool)
        print(f"  {x:5.1f}x {f[1][:14]:14} tradeable from {T(f[0])} age {f[2]:.1f}h mcap ${(f[3] or 0)/1e3:,.0f}k liq ${(f[4] or 0)/1e3:,.0f}k buyers {f[6]} | scanner {'never saw it' if lagmin is None else '%+.0f min vs radar' % lagmin} -> {tag}")
    print(f"  tradeable-then-2x+ coins: {grew} | qualifying: {len(ok)} -> {'PASS so far' if len(ok) >= 2 else 'not yet'}")
