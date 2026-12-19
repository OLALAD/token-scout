"""sakura2.py (read-only): history of the SAKURA ETH alert of Dec 19 14:30."""
import sqlite3, time
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
db = sqlite3.connect("tokens.db")
for r in db.execute("select chain,pool,symbol,sent_at,fdv,price_usd from momentum_alerts where upper(symbol) like '%SAKURA%' and sent_at>1797670000 order by sent_at").fetchall():
    print("ALERT", r[0], r[2], T(r[3]), "mcap", r[4], "| pool", r[1][:14])
    pool = r[1]
    for c in db.execute("select first_seen,fdv0,liq0,age_h,h1,reason from candidates where chain=? and pool=?", (r[0], pool)): print("  candidate first seen", T(c[0]), "mcap", c[1], "liq", c[2], "age_h", round(c[3] or 0, 1), "h1", c[4], c[5])
    for w in db.execute("select sent_at,fdv,reason from watch_alerts where chain=? and pool=? order by sent_at", (r[0], pool)): print("  earlier watch", T(w[0]), w[1], w[2])
    for p in db.execute("select ts,price_usd,liquidity from alert_prices where chain=? and pool=? and ts>=? order by ts", (r[0], pool, r[3])).fetchall()[::4][:14]: print("   ", T(p[0]), f"{p[1]/r[5]:.2f}x", f"liq ${p[2] or 0:,.0f}")
    for q in db.execute("select min(first_seen) from eth_radar where 0").fetchall(): pass
    row = db.execute("select min(ts),max(fdv) from eth_radar where pool=?", (pool,)).fetchone(); print("  radar first", T(row[0]) if row[0] else "-", "max mcap", row[1])
