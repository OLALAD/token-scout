import sqlite3, time
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
P = "0x4e87eac9fe8f2ae6867b7d9713d29161f2df94c50cf80896b59e95679b517289"
for r in db.execute("select first_seen,reason,fdv0,liq0,age_h,h1 from candidates where chain='eth' and pool=?", (P,)): print("candidate:", T(r[0]), r[1:])
for r in db.execute("select first_seen,reason from shadow where chain='eth' and pool=?", (P,)): print("shadow:", T(r[0]), r[1])
for r in db.execute("select sent_at,reason from watch_alerts where chain='eth' and pool=?", (P,)): print("watch:", T(r[0]), r[1])
print("eth candidates logged since 13:00:", db.execute("select count(*) from candidates where chain='eth' and first_seen>?", (time.time()-1800,)).fetchone()[0])
