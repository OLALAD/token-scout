"""solradar.py (read-only): Solana radar review: pools that grew 3x+ after our first snapshot; was the scanner aware, and how early were we vs the scanner?"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
try: n, pools, t0 = db.execute("select count(*), count(distinct pool), min(ts) from sol_radar").fetchone()
except Exception as e: raise SystemExit("no data yet: " + str(e)[:50])
print(f"radar rows {n}, pools {pools}, since {T(t0) if t0 else '-'}")
rows = []
for pool in [r[0] for r in db.execute("select distinct pool from sol_radar")]:
    s = db.execute("select ts,symbol,age_h,fdv,liq,h1,buyers,vol1,price from sol_radar where pool=? order by ts", (pool,)).fetchall()
    if len(s) < 2 or not s[0][8]: continue
    best = max(s, key=lambda x: x[8] or 0)
    rows.append(((best[8] or 0) / s[0][8], pool, s[0], best, len(s)))
rows.sort(key=lambda r: -r[0])
print(f"pools with 2+ snapshots: {len(rows)} | 3x+: {sum(1 for r in rows if r[0] >= 3)} | 2x+: {sum(1 for r in rows if r[0] >= 2)}")
print("\nFIRST snapshot of growers (3x+), and whether/when the scanner saw them:")
for x, pool, f, b, k in rows:
    if x < 3: break
    c = db.execute("select min(first_seen), reason from candidates where chain='solana' and pool=?", (pool,)).fetchone()
    seen = f"scanner first saw it {T(c[0])} ({'+%.0f min after radar' % ((c[0] - f[0]) / 60)}) reason {c[1]}" if c and c[0] else "scanner never saw it"
    print(f"  {x:5.1f}x {f[1][:14]:14} radar {T(f[0])} age {f[2]:.1f}h mcap ${f[3]/1e3:,.0f}k liq ${f[4]/1e3:,.0f}k 1h {f[5]:+.0f}% buyers {f[6]} | peak mcap ${b[3]/1e3:,.0f}k | {seen}")
