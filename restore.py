"""Restore helper (never prints secrets). Usage: python restore.py <telegram_file_id> [out.db]
Downloads a DATABASE BACKUP file from the private Telegram chat through the bot, unpacks it, checks it, and prints table row counts."""
import gzip, os, shutil, sqlite3, sys
import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

def fetch(file_id, out="tokens.db"):
    r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getFile", params={"file_id": file_id}, timeout=30).json()
    if not r.get("ok"):
        raise SystemExit("getFile failed: " + str(r.get("description")))
    path = r["result"]["file_path"]
    gz = out + ".gz"
    with requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", stream=True, timeout=300) as resp:
        resp.raise_for_status()
        with open(gz, "wb") as f:
            shutil.copyfileobj(resp.raw, f)
    with gzip.open(gz, "rb") as fi, open(out, "wb") as fo:
        shutil.copyfileobj(fi, fo)
    os.remove(gz)
    c = sqlite3.connect(out)
    ok = c.execute("PRAGMA integrity_check").fetchone()[0]
    counts = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    c.close()
    return ok, counts

if __name__ == "__main__":
    ok, counts = fetch(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "tokens.db")
    print("integrity:", ok)
    for k in ("momentum_alerts", "watch_alerts", "candidates", "shadow", "shadow_prices", "eth_radar", "bsc_radar"):
        if k in counts: print(f"  {k}: {counts[k]} rows")
