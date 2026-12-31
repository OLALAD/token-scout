import sqlite3, time, collections
db = sqlite3.connect("tokens.db"); now = time.time()
for days in (2, 7):
    print(f"--- last {days} days ---")
    c = collections.Counter()
    for (r,) in db.execute("select reason from shadow where first_seen>? and reason like 'watch %'", (now - days*86400,)):
        for p in r[6:].split(" + "): c[p.split(":")[0] if not p.startswith("re-alert") else "re-alert"] += 1
    print("watch reasons (a watch can have several):", dict(c))
    s = collections.Counter(r for (r,) in db.execute("select reason from shadow where first_seen>? and reason not like 'watch %'", (now - days*86400,)))
    print("blocked reasons:", dict(s))
    print("alerts:", db.execute("select count(*) from momentum_alerts where sent_at>?", (now - days*86400,)).fetchone()[0], "watches:", db.execute("select count(*) from watch_alerts where sent_at>?", (now - days*86400,)).fetchone()[0])
# which alerts/watches per day
for d in range(7, -1, -1):
    a = db.execute("select count(*) from momentum_alerts where sent_at between ? and ?", (now-(d+1)*86400, now-d*86400)).fetchone()[0]
    w = db.execute("select count(*) from watch_alerts where sent_at between ? and ?", (now-(d+1)*86400, now-d*86400)).fetchone()[0]
    print(f"day -{d}: alerts {a} watches {w}")
print("OBLIT:", db.execute("select 'watch',reason from watch_alerts where symbol='OBLIT'").fetchall(), db.execute("select 'alert' from momentum_alerts where symbol='OBLIT'").fetchall())
