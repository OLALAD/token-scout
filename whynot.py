import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time(); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = db.execute("select chain,pool,symbol,max(ts),max(score),min(risk),max(fdv),max(liquidity) from momentum_log where ts>? group by chain,pool order by max(ts) desc", (now - 18 * 3600,)).fetchall()
print("coins scored in last 18h:", len(rows))
wm = {}
try:
    for ch, pool, ts, h1 in db.execute("select chain,pool,ts,h1 from weakmom_log where ts>?", (now - 18 * 3600,)): wm[(ch, pool)] = h1
except Exception as e: print("no weakmom_log yet", e)
sh = {(r[0], r[1]): r[2] for r in db.execute("select chain,pool,reason from shadow where first_seen>?", (now - 18 * 3600,))}
sent = {(r[0], r[1]) for tb in ("momentum_alerts", "watch_alerts") for r in db.execute(f"select chain,pool from {tb} where sent_at>?", (now - 18 * 3600,))}
for ch, pool, sym, ts, sc, rk, fdv, liq in rows[:40]:
    k = (ch, pool)
    why = "SENT" if k in sent else ("shadow: " + sh[k]) if k in sh else (f"weak momentum (1h {wm[k]:+.0f}%)" if k in wm else "no log (dropped silently: score/risk/other gate)")
    print(f"  {T(ts)} {sym[:12]:12} {ch:6} score {sc:3.0f} risk {rk:3.0f} mcap ${fdv:>10,.0f} liq ${liq:>9,.0f} -> {why}")
