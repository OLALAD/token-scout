"""lagreport.py (read-only): real delay between the start of each scan and the moment Telegram accepted each alert/watch message."""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M:%S", time.gmtime(t + 3600))
try:
    rows = db.execute("SELECT kind,symbol,scan_start,send_start,send_done,ok FROM alert_lag ORDER BY scan_start").fetchall()
except Exception:
    rows = []
print(len(rows), "messages logged since lag logging started")
for kind, sym, s0, t1, t2, ok in rows:
    print(f"{kind:5} {sym[:10]:10} scan started {T(s0)} | processed for {t1 - s0:5.0f}s before sending | Telegram call {t2 - t1:4.1f}s | total {t2 - s0:5.0f}s {'' if ok else 'FAILED'}")
if rows:
    tot = [r[4] - r[2] for r in rows]
    print(f"median total {st.median(tot):.0f}s | slowest {max(tot):.0f}s | fastest {min(tot):.0f}s")
