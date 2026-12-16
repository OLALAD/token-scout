"""'Scanner alive' message, once every 6 hours (00:00, 06:00, 12:00, 18:00 Lagos time).
Runs at the end of every cloud run and sends only in the first run of each 6-hour slot."""
import os
import sqlite3
import time

import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT = os.getenv("TELEGRAM_CHAT_ID")
force = os.getenv("FORCE") == "1"

db = sqlite3.connect("tokens.db", timeout=60)
db.execute("CREATE TABLE IF NOT EXISTS heartbeat_sent (slot TEXT PRIMARY KEY)")
lt = time.localtime()
slot = time.strftime("%Y-%m-%d", lt) + f"-{lt.tm_hour // 6}"
if not force and db.execute("SELECT 1 FROM heartbeat_sent WHERE slot = ?", (slot,)).fetchone():
    raise SystemExit("already sent for this slot")


def one(sql, params=()):
    try:
        return db.execute(sql, params).fetchone()[0]
    except Exception:
        return None


now = time.time()
since = now - 6 * 3600
seen = one("SELECT COUNT(*) FROM candidates WHERE first_seen > ?", (since,)) or 0
passed = one("SELECT COUNT(*) FROM candidates WHERE first_seen > ? AND reason IN ('passed','lowcap rules')", (since,)) or 0
alerts = one("SELECT COUNT(*) FROM momentum_alerts WHERE sent_at > ?", (since,)) or 0
blocked = one("SELECT COUNT(*) FROM shadow WHERE first_seen > ?", (since,)) or 0
tracked = one("SELECT COUNT(DISTINCT pool) FROM momentum_alerts WHERE sent_at > ?", (now - 24 * 3600,)) or 0
last_seen = one("SELECT MAX(first_seen) FROM candidates")
ago = (now - last_seen) / 60 if last_seen else None

lines = ["SCANNER ALIVE " + time.strftime("%H:%M", lt),
         f"Last 6 hours: {seen} new coins looked at, {passed} passed the first filters, "
         f"{blocked} then blocked by safety rules, {alerts} alerts sent.",
         f"Alerted coins being tracked (24h): {tracked}."]
ok_runs = one("SELECT COUNT(*) FROM run_health WHERE ts > ? AND cycles > 0 AND scout_died = 0", (now - 3600,)) or 0
if (ago is None or ago > 60) and ok_runs >= 3:
    # Dec 16: a quiet market is not a stuck scanner - runs are finishing scan cycles, there is just nothing new
    lines.append(f"No new coin for {'a long time' if ago is None else f'{ago:.0f} minutes'}, but the scanner is running normally ({ok_runs} good runs in the last hour). The market is just quiet.")
elif ago is None or ago > 60:
    lines.append("WARNING: the scanner has not seen a new coin for "
                 + ("a long time" if ago is None else f"{ago:.0f} minutes")
                 + ". It may be stuck. Check the Actions tab on GitHub.")
else:
    lines.append(f"Last new coin seen {ago:.0f} minutes ago. All good.")
try:
    r6 = db.execute("SELECT COUNT(*), AVG(stalls), SUM(tracebacks), SUM(locked), SUM(scout_died) FROM run_health WHERE ts>?", (since,)).fetchone()
    if r6 and r6[0]:
        lines.append(f"Health (6h): {r6[0]} runs, {r6[1]:.0f} rate-limit waits per run, {int(r6[2] or 0)} errors, {int(r6[3] or 0)} locked-database, {int(r6[4] or 0)} failed scans.")
except Exception:
    pass
body = "\n".join(lines)

if not TOKEN or not CHAT:
    print(body)
    raise SystemExit("no Telegram settings")
r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                  data={"chat_id": CHAT, "text": body}, timeout=20)
if r.status_code == 200:
    db.execute("INSERT OR IGNORE INTO heartbeat_sent VALUES (?)", (slot,))
    db.commit()
    print("heartbeat sent")
else:
    print("heartbeat failed:", r.status_code)
