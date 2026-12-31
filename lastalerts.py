import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time(); T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600)) + " Lagos"
for tb in ("momentum_alerts", "watch_alerts"):
    rows = db.execute(f"select symbol,chain,sent_at,fdv from {tb} order by sent_at desc limit 6").fetchall()
    print(tb, "- last 24h:", db.execute(f"select count(*) from {tb} where sent_at>?", (now - 86400,)).fetchone()[0], "| last 12h:", db.execute(f"select count(*) from {tb} where sent_at>?", (now - 43200,)).fetchone()[0])
    for r in rows: print("   ", r[0], r[1], T(r[2]), f"${r[3]:,.0f}")
print("shadow reasons last 12h:", db.execute("select reason,count(*) from shadow where first_seen>? group by reason order by 2 desc limit 8", (now - 43200,)).fetchall())
