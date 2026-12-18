"""Daily database backup to your private Telegram chat (once per day, first run after 03:00 Lagos time).
Sends a compressed copy of tokens.db as a file. Skips with a short message if the file is over Telegram's 49 MB bot limit."""
import gzip, os, shutil, sqlite3, time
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
gz = snap + ".gz"
with open(snap, "rb") as fi, gzip.open(gz, "wb", compresslevel=6) as fo:
    shutil.copyfileobj(fi, fo)
os.remove(snap)
size = os.path.getsize(gz)
print(f"backup: {size/1e6:.1f} MB compressed")

def say(text):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHAT, "text": text}, timeout=20)

if not TOKEN or not CHAT:
    raise SystemExit("no Telegram settings")
if size > 49 * 1024 * 1024:
    say(f"DATABASE BACKUP skipped: the file is {size/1e6:.0f} MB, over Telegram's 49 MB limit. Tell Claude so we can trim it.")
else:
    with open(gz, "rb") as f:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument",
                          data={"chat_id": CHAT, "caption": f"DATABASE BACKUP {day} ({size/1e6:.1f} MB). Keep this file: it is a full copy of the scanner's history. Not needed unless something is lost."},
                          files={"document": (gz, f)}, timeout=300)
    print("telegram:", r.status_code)
    if r.status_code != 200:
        db.execute("DELETE FROM backup_sent WHERE day=?", (day,)); db.commit()   # try again on the next run
        say("DATABASE BACKUP failed to send today; it will retry.")
os.remove(gz)
