import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
try:
    rows = db.execute("select chain,symbol,ts,fdv,h1,pool from volfeed_log order by ts desc limit 20").fetchall()
except Exception as e:
    print("no volfeed_log yet:", e); raise SystemExit
try:
    print("feed checks (newest first): when | chain | pools read | fit age/liq/+10% | new to scanner")
    for ch, ts, f, fit, nw in db.execute("select chain,ts,fetched,fit,new from volfeed_check order by ts desc limit 8"): print(f"  {time.strftime('%d %H:%M', time.gmtime(ts+3600))} {ch:6} {f:3d} {fit:3d} {nw:3d}")
except Exception as e: print("no volfeed_check yet")
print("volume feed coins logged:", db.execute("select count(*) from volfeed_log").fetchone()[0])
for ch, sym, ts, fdv, h1, pool in rows:
    sc = db.execute("select max(score),min(risk) from momentum_log where chain=? and pool=?", (ch, pool)).fetchone()
    sh = db.execute("select reason from shadow where chain=? and pool=? limit 1", (ch, pool)).fetchone()
    sent = db.execute("select 1 from momentum_alerts where chain=? and pool=?", (ch, pool)).fetchone() or db.execute("select 1 from watch_alerts where chain=? and pool=?", (ch, pool)).fetchone()
    print(f"  {time.strftime('%d %H:%M', time.gmtime(ts+3600))} {sym[:16]:16} {ch:6} mcap ${fdv:>10,.0f} 1h {h1:+.0f}% score {sc[0]} risk {sc[1]} | blocked: {sh[0] if sh else '-'} | sent: {'yes' if sent else 'no'}")
