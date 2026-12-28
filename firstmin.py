"""firstmin.py (read-only): what happens to coins the scanner first saw in their first ~45 minutes at $1.5k-$10k market cap?
Uses candidates + candidate_prices (our own tracking). NOTE: the scanner only sees a slice of all launches, and readings are every few minutes, so quick drops are under-counted."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
rows = db.execute("select chain,pool,symbol,first_seen,fdv0,liq0,age_h,reason from candidates where age_h is not null and age_h<=0.75 and fdv0>=1500 and fdv0<=10000 and first_seen<?", (now - 24*3600,)).fetchall()
print("coins first seen within 45 min of launch, $1.5k-$10k mcap, tracked 24h+:", len(rows))
by = {}
for ch, pool, sym, fs, f0, l0, age, reason in rows:
    ps = db.execute("select ts,fdv,liquidity from candidate_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, fs)).fetchall()
    if len(ps) < 5: continue
    ok = [(t, f) for t, f, l in ps if f and (l or 0) >= 2000]
    peak = max([f for t, f in ok] + [f0]); last = ps[-1]; dead = (last[2] or 0) < 1000 or (last[1] or 0) < 0.3 * f0
    first20 = next((t for t, f in ok if f >= 20000), None)
    # paper from first sight: sell at 1.5x, stop at -30%
    out = None
    for t, f, l in ps:
        if (l or 0) < 1000 or not f: out = 0.0; break
        if f >= 1.5 * f0: out = 1.5; break
        if f <= 0.7 * f0: out = 0.7; break
    if out is None: out = min((last[1] or 0) / f0, 1.5)
    # scanner-style: buy at first $20k crossing
    late = None
    if first20:
        e = next(f for t, f in ok if t == first20)
        seq = [(t, f, l) for t, f, l in ps if t >= first20]; late = None
        for t, f, l in seq:
            if (l or 0) < 1000 or not f: late = 0.0; break
            if f >= 1.5 * e: late = 1.5; break
            if f <= 0.7 * e: late = 0.7; break
        if late is None: late = min((seq[-1][1] or 0) / e, 1.5)
    b = "$1.5k-5k" if f0 < 5000 else "$5k-10k"
    by.setdefault((ch, b), []).append(dict(peak=peak / f0, peak_abs=peak, dead=dead, out=out, hit20=bool(first20), late=late, mins20=((first20 - fs) / 60 if first20 else None)))
for (ch, b), g in sorted(by.items()):
    n = len(g); h20 = [x for x in g if x["hit20"]]
    pct = lambda k: f"{100*k//n}%"
    print(f"\n== {ch} {b}: n={n}")
    print(f"  reached $20k: {len(h20)} ({pct(len(h20))}) | $50k: {pct(sum(x['peak_abs']>=50000 for x in g))} | $100k: {pct(sum(x['peak_abs']>=100000 for x in g))} | 2x: {pct(sum(x['peak']>=2 for x in g))} | 5x: {pct(sum(x['peak']>=5 for x in g))} | dead by 24h: {pct(sum(x['dead'] for x in g))}")
    print(f"  paper (buy at first sight, sell 1.5x / stop -30%): avg {sum(x['out'] for x in g)/n:.2f}x")
    if h20:
        print(f"  coins that reached $20k: median minutes to get there {sorted(x['mins20'] for x in h20)[len(h20)//2]:.0f} | paper if bought AT $20k: avg {sum(x['late'] for x in h20)/len(h20):.2f}x")
