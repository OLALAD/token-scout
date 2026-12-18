"""restoretest.py: dry run of the restore path. Makes a fresh backup of the live DB, sends it to your Telegram as a TEST file,
downloads it back through the bot using its file id (the id is never printed), unpacks it and compares row counts with the live database."""
import lzma, os, shutil, sqlite3, time
import requests
import restore

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN"); CHAT = os.getenv("TELEGRAM_CHAT_ID")
live = sqlite3.connect("tokens.db", timeout=60)
snap = "rt-test.db"; d = sqlite3.connect(snap); live.backup(d); d.close()
xz = snap + ".xz"
with open(snap, "rb") as fi, lzma.open(xz, "wb", preset=6) as fo: shutil.copyfileobj(fi, fo)
os.remove(snap)
PART = 15 * 1024 * 1024
ids = []
with open(xz, "rb") as f:
    i = 0
    while True:
        chunk = f.read(PART)
        if not chunk: break
        i += 1
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendDocument", data={"chat_id": CHAT, "caption": f"RESTORE TEST part {i} (you can delete this). It proves a backup can be downloaded and opened."}, files={"document": (f"restore-test.part{i}", chunk)}, timeout=300).json()
        ids.append(r["result"]["document"]["file_id"])
os.remove(xz)
print("parts sent:", len(ids))
ok, counts = restore.fetch(ids, "restored.db")
print("round trip done. integrity:", ok)
bad = 0
for t in ("momentum_alerts", "watch_alerts", "candidates", "shadow", "shadow_prices", "eth_radar", "bsc_radar"):
    try: n = live.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    except Exception: continue
    m = counts.get(t)
    flag = "OK" if m is not None and abs(n - m) <= max(50, n * 0.01) else "DIFF"
    bad += flag == "DIFF"
    print(f"  {t}: live {n} | restored {m} | {flag}")
print("RESULT:", "restore path works" if ok == "ok" and not bad else "PROBLEM, look above")
