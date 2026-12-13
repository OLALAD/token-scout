"""ethradar.py (read-only): ETH early radar results. Which new ETH pools grew 3x+ after we first saw them, and what did they look like at that first snapshot?"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
try: n, pools, t0 = db.execute("select count(*), count(distinct pool), min(ts) from eth_radar").fetchone()
except Exception as e: raise SystemExit("no radar data yet: " + str(e)[:60])
print(f"radar rows {n}, distinct pools {pools}, since {T(t0) if t0 else '-'}")
alerted = {r[0] for r in db.execute("select pool from watch_alerts where chain='eth' union select pool from momentum_alerts where chain='eth'")}
seen = {r[0]: r[1] for r in db.execute("select pool, reason from candidates where chain='eth'")}
rows = []
for pool in [r[0] for r in db.execute("select distinct pool from eth_radar")]:
    snaps = db.execute("select ts,symbol,age_h,fdv,liq,h1,buys,sells,buyers,vol1,price from eth_radar where pool=? order by ts", (pool,)).fetchall()
    if len(snaps) < 2: continue
    f = snaps[0]; best = max(snaps, key=lambda s: s[10] or 0)
    if f[10]: rows.append(((best[10] or 0) / f[10], pool, f, best, snaps[-1], len(snaps)))
rows.sort(key=lambda r: -r[0])
runners = [r for r in rows if r[0] >= 3]
print(f"pools with 2+ snapshots: {len(rows)} | grew 3x+ (price): {len(runners)} | 2x+: {sum(1 for r in rows if r[0] >= 2)}")
print("\nFIRST snapshot of the pools that grew 3x+ (what could we have seen early):")
for x, pool, f, b, l, n in runners[:12]:
    tag = "WE ALERTED/WATCHED" if pool in alerted else f"scanner: {seen.get(pool, 'never in candidates')}"
    print(f"  {x:5.1f}x {f[1][:14]:14} seen {T(f[0])} age {f[2]:.1f}h mcap ${f[3]/1e3:,.0f}k liq ${f[4]/1e3:,.0f}k 1h {f[5]:+.0f}% buyers {f[8]} vol1 ${f[9]/1e3:,.0f}k | peak mcap ${b[3]/1e3:,.0f}k | {tag}")
print("\nbaseline: first snapshots of all pools, median:", end=" ")
import statistics
if rows: print(f"liq ${statistics.median(r[2][4] for r in rows)/1e3:,.0f}k, buyers {statistics.median(r[2][8] for r in rows):.0f}, age {statistics.median(r[2][2] for r in rows):.1f}h")
