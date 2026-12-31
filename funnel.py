import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
print("per 6h bucket (Lagos), newest first: new coins seen | scored (momentum_log coins) | blocked(shadow) | sent alerts | sent watches")
for i in range(0, 16):
    hi = now - i * 6 * 3600; lo = hi - 6 * 3600
    seen = db.execute("select count(*) from candidates where first_seen>=? and first_seen<?", (lo, hi)).fetchone()[0]
    sc = db.execute("select count(distinct chain||pool) from momentum_log where ts>=? and ts<?", (lo, hi)).fetchone()[0]
    sh = db.execute("select count(*) from shadow where first_seen>=? and first_seen<?", (lo, hi)).fetchone()[0]
    al = db.execute("select count(*) from momentum_alerts where sent_at>=? and sent_at<?", (lo, hi)).fetchone()[0]
    wa = db.execute("select count(*) from watch_alerts where sent_at>=? and sent_at<?", (lo, hi)).fetchone()[0]
    print(f"  {time.strftime('%d %b %H:%M', time.gmtime(lo+3600))}-{time.strftime('%H:%M', time.gmtime(hi+3600))}: seen {seen:3d} | scored {sc:3d} | blocked {sh:3d} | alerts {al} | watch {wa}")
print("candidates passed age (passed_at) last 6h buckets:", [db.execute("select count(*) from candidates where passed_at>=? and passed_at<?", (now-(i+1)*6*3600, now-i*6*3600)).fetchone()[0] for i in range(8)])
print("aged 6h+ candidates last 12h (should have been re-checked):", db.execute("select count(*) from candidates where first_seen between ? and ?", (now-18*3600, now-6*3600)).fetchone()[0])
