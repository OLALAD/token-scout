"""Daily database backup to your private Telegram chat (once per day, first run after 03:00 Lagos time).
Sends a compressed copy of tokens.db in parts under 15 MB (so the bot can download them again to restore)."""
import lzma, os, shutil, sqlite3, time
import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT = os.getenv("TELEGRAM_CHAT_ID")
force = os.getenv("FORCE") == "1"
db = sqlite3.connect("tokens.db", timeout=60)
db.execute("CREATE TABLE IF NOT EXISTS backup_sent (day TEXT PRIMARY KEY)")
lt = time.localtime()
day = time.strftime("%Y-%m-%d", lt)
if not force and (lt.tm_hour < 3 or db.execute("SELECT 1 FROM backup_sent WHERE day=?", (day,)).fetchone()):
    raise SystemExit("backup: not due")
# claim first so two overlapping runs never send twice
db.execute("INSERT OR IGNORE INTO backup_sent VALUES (?)", (day,)); db.commit()

snap = f"backup-{day}.db"
dst = sqlite3.connect(snap)
db.backup(dst); dst.close()
xz = snap + ".xz"
with open(snap, "rb") as fi, lzma.open(xz, "wb", preset=6) as fo:
    shutil.copyfileobj(fi, fo)
os.remove(snap)
size = os.path.getsize(xz)
PART = 15 * 1024 * 1024      # Telegram lets the bot download files up to 20 MB, so each part stays under 15 MB
parts = []
with open(xz, "rb") as f:
    i = 0
    while True:
        chunk = f.read(PART)
        if not chunk: break
        i += 1
        name = f"{xz}.part{i}"
        open(name, "wb").write(chunk); parts.append(name)
os.remove(xz)
print(f"backup: {size/1e6:.1f} MB compressed in {len(parts)} part(s)")

def say(text):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHAT, "text": text}, timeout=20)

if not TOKEN or not CHAT:
    raise SystemExit("no Telegram settings")
if size > 150 * 1024 * 1024:
    say(f"DATABASE BACKUP skipped: the file is {size/1e6:.0f} MB, too large. Tell Claude so we can trim it.")
else:
    failed = False
    for n, name in enumerate(parts, 1):
        with open(name, "rb") as f:
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument",
                              data={"chat_id": CHAT, "caption": f"DATABASE BACKUP {day}, part {n} of {len(parts)} ({os.path.getsize(name)/1e6:.1f} MB). Keep all parts: together they are a full copy of the scanner's history."},
                              files={"document": (name, f)}, timeout=300)
        print("telegram:", r.status_code)
        failed = failed or r.status_code != 200
    if failed:
        db.execute("DELETE FROM backup_sent WHERE day=?", (day,)); db.commit()   # try again on the next run
        say("DATABASE BACKUP failed to send today; it will retry.")
for name in parts:
    os.remove(name)
