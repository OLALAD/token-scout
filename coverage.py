"""coverage.py: one line for the daily report - how much the scanner actually saw in the last 24h, so a quiet day is visibly a flat market."""
import sqlite3, time
db = sqlite3.connect("tokens.db", timeout=60); now = time.time(); s = now - 86400
try:
    n = db.execute("select count(*) from candidates where first_seen>?", (s,)).fetchone()[0]
    rs = db.execute("select reason,count(*) from candidates where first_seen>? group by reason order by 2 desc limit 4", (s,)).fetchall()
    a = db.execute("select count(*) from momentum_alerts where sent_at>?", (s,)).fetchone()[0]
    w = db.execute("select count(*) from watch_alerts where sent_at>?", (s,)).fetchone()[0]
    print(f"Coverage 24h: {n} new coins seen | {a} alerts, {w} watch | top first rejections: " + ", ".join(f"{r} {c}" for r, c in rs))
except Exception as e:
    print("Coverage: n/a")
