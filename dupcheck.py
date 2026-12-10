"""dupcheck.py (read-only): which coins were sent more than once in the last 24h, and how."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M:%S", time.gmtime(t + 3600))
print("normal alerts sent more than once (same pool):")
for sym, ch, pool, n, ts in db.execute("select symbol,chain,pool,count(*),group_concat(sent_at) from momentum_alerts where sent_at>? group by chain,pool having count(*)>1", (now-86400,)):
    print(" ", sym, ch, "x", n, [T(float(x)) for x in ts.split(",")])
print("same symbol, different pools (alerts+watch):")
for r in db.execute("select symbol,chain,count(distinct pool),count(*) from (select symbol,chain,pool from momentum_alerts where sent_at>? union all select symbol,chain,pool from watch_alerts where sent_at>?) group by symbol,chain having count(distinct pool)>1", (now-86400, now-86400)): print(" ", r)
print("normal alert AND watch message for the same pool:")
for r in db.execute("select a.symbol,a.chain,a.sent_at,w.sent_at,w.reason from momentum_alerts a join watch_alerts w on a.chain=w.chain and a.pool=w.pool where a.sent_at>? or w.sent_at>?", (now-86400, now-86400)): print(" ", r[0], r[1], "alert", T(r[2]), "watch", T(r[3]), r[4])
print("all sends last 12h (alert_lag):")
try:
    for k, s, n, t in db.execute("select kind,symbol,network,t_send from alert_lag where t_send>? order by t_send", (now-12*3600,)): print(" ", T(t), k, s, n)
except Exception as e: print(" ", e)
