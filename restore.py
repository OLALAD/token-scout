"""Restore helper (never prints secrets). Usage: python restore.py <id1,id2,...> [out.db]
Downloads the DATABASE BACKUP parts from the private Telegram chat through the bot (in order), joins and unpacks them, checks the result,
and prints table row counts. With the id "auto" it uses backup files you sent to the bot chat in the last 24 hours (the bot sees what you send it)."""
import lzma, os, shutil, sqlite3, sys
import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

def _get(file_id, dest):
    r = requests.get(f"https://api.telegram.org/bot{TOKEN}/getFile", params={"file_id": file_id}, timeout=30).json()
    if not r.get("ok"):
        raise SystemExit("getFile failed: " + str(r.get("description")))
    with requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{r['result']['file_path']}", stream=True, timeout=300) as resp:
        resp.raise_for_status()
        with open(dest, "ab") as f:
            shutil.copyfileobj(resp.raw, f)

def auto_ids():
    ups = requests.get(f"https://api.telegram.org/bot{TOKEN}/getUpdates", params={"limit": 100}, timeout=30).json().get("result", [])
    found = {}
    for u in ups:
        d = (u.get("message") or {}).get("document")
        if d and "backup-" in (d.get("file_name") or "") and ".part" in d["file_name"]:
            found[d["file_name"]] = d["file_id"]
    names = sorted(found, key=lambda n: (n.split(".part")[0], int(n.split(".part")[1])))
    if not names: raise SystemExit("no backup parts found in the last 24 hours of bot messages: send the parts to the bot chat first")
    day = names[-1].split(".db")[0]
    return [found[n] for n in names if n.startswith(day)]

def fetch(ids, out="tokens.db"):
    if isinstance(ids, str):
        ids = auto_ids() if ids == "auto" else ids.split(",")
    xz = out + ".xz"
    if os.path.exists(xz): os.remove(xz)
    for fid in ids:
        _get(fid.strip(), xz)
    with lzma.open(xz, "rb") as fi, open(out, "wb") as fo:
        shutil.copyfileobj(fi, fo)
    os.remove(xz)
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
