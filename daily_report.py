"""
Sends the results report to Telegram once a day (around 20:00 Lagos time).
Used by the cloud runner, where you can't open a terminal to run report.py yourself.
"""
import html
import os
import sqlite3
import subprocess
import sys
import time

import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT = os.getenv("TELEGRAM_CHAT_ID")
SEND_HOUR = 20

db = sqlite3.connect("tokens.db", timeout=30)
db.execute("CREATE TABLE IF NOT EXISTS daily_sent (day TEXT PRIMARY KEY)")
today = time.strftime("%Y-%m-%d")
force = os.getenv("FORCE") == "1"

if not force:
    if time.localtime().tm_hour != SEND_HOUR:
        raise SystemExit("not report time")
    if db.execute("SELECT 1 FROM daily_sent WHERE day = ?", (today,)).fetchone():
        raise SystemExit("already sent today")


def run(script, *args):
    try:
        r = subprocess.run([sys.executable, script, *args], capture_output=True,
                           text=True, timeout=120)
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return f"({script} failed: {type(e).__name__})"


def newest_rows(text, limit):
    """Keep the table header and the NEWEST alert rows that fit (the table is oldest first)."""
    text = text.strip()
    if len(text) <= limit:
        return text
    lines = text.split("\n")
    hdr = next((i for i, l in enumerate(lines) if l.startswith("Token")), None)
    if hdr is None:
        return cut(text, limit)
    end = hdr + 1
    while end < len(lines) and lines[end].strip() and not lines[end].startswith("="):
        end += 1
    rows = lines[hdr + 1:end]
    head, tail = lines[:hdr + 1], lines[end:]
    while rows and len("\n".join(head + ["(older alerts not shown)"] + rows + tail)) > limit:
        rows.pop(0)
    return "\n".join(head + ["(older alerts not shown)"] + rows + tail)


def cut(text, limit):
    """Shorten at a line boundary so no line is chopped in half."""
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit("\n", 1)[0] + "\n..."


parts = [
    "DAILY REPORT " + time.strftime("%Y-%m-%d"),
    cut(run("scoreboard.py"), 700),
    cut(run("coverage.py"), 220),
    newest_rows(run("report.py").split("EARLY-LAUNCH ALERTS")[0], 2200),
    cut(run("shadow.py"), 1000),
    cut(run("candidates.py"), 1000),
]
body = "\n\n".join(p for p in parts if p)[:3900]
# Dec 31: the rule scorecard goes out as its own message once a week (Sunday report), or on demand with FORCE_SCORECARD=1
score_body = ""
if time.localtime().tm_wday == 6 or os.getenv("FORCE_SCORECARD") == "1":
    score_body = cut(run("scorecard.py"), 3500)

if not TOKEN or not CHAT:
    print(body)
    raise SystemExit("no Telegram settings")

r = None
for attempt in range(4):
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                          data={"chat_id": CHAT, "parse_mode": "HTML",
                                "text": "<pre>" + html.escape(body) + "</pre>"}, timeout=20)
        if r.status_code == 200:
            break
        print("telegram status", r.status_code, "attempt", attempt + 1)
    except Exception as e:
        print("telegram send failed:", type(e).__name__, "attempt", attempt + 1)
    time.sleep(5)
if r is None:
    raise SystemExit("telegram not reachable, will try again next run")
print("telegram:", r.status_code)
if r.status_code == 200 and score_body:
    try:
        requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                      data={"chat_id": CHAT, "parse_mode": "HTML", "text": "<pre>" + html.escape(score_body) + "</pre>"}, timeout=20)
    except Exception as e:
        print("scorecard send failed:", type(e).__name__)
if r.status_code == 200 and not force:
    db.execute("INSERT OR IGNORE INTO daily_sent VALUES (?)", (today,))
    db.commit()
