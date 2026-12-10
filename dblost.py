"""dblost.py (read-only): look for stretches of missing data in the saved database (explains repeat alerts)."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
print("watch_alerts:")
for r in db.execute("select symbol,chain,reason,sent_at from watch_alerts order by sent_at desc limit 14"): print("  ", T(r[3]), r[0], r[1], r[2])
print("scan activity per 10 min (candidates logged), last 2h:")
rows = db.execute("select cast(first_seen/600 as int)*600 b, count(*) from candidates where first_seen>? group by b order by b", (now-7200,)).fetchall()
for b, c in rows: print("  ", T(b), c)
print("momentum_log per 10 min:")
for b, c in db.execute("select cast(ts/600 as int)*600 b, count(*) from momentum_log where ts>? group by b order by b", (now-7200,)): print("  ", T(b), c)
try:
    print("alert_lag rows (time sent):")
    cols = [r[1] for r in db.execute("pragma table_info(alert_lag)")]; print("  cols", cols)
    for r in db.execute("select * from alert_lag order by rowid desc limit 12"): print("  ", r)
except Exception as e: print(e)
