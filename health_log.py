"""health_log.py - the scanner checks itself (Dec 10).
Runs at the end of every cloud run. Reads that run's four job logs, stores the numbers in the database (run_health table),
and sends ONE Telegram warning (at most once per 3 hours) if something is actually wrong. The heartbeat and the daily report
show the totals, so you no longer have to ask for a check."""
import os, re, sqlite3, time, requests
db = sqlite3.connect("tokens.db", timeout=60)
db.execute("""CREATE TABLE IF NOT EXISTS run_health (ts REAL, stalls INTEGER, tracebacks INTEGER, locked INTEGER, cycles INTEGER,
              alerts INTEGER, gt_scout INTEGER, gt_follow INTEGER, gt_shadow INTEGER, gt_wallets INTEGER, scout_died INTEGER)""")
db.execute("CREATE TABLE IF NOT EXISTS health_sent (ts REAL)")
def read(fn):
    try: return open(fn, errors="ignore").read()
    except Exception: return ""
logs = {k: read(k + ".log") for k in ("scout", "follow", "wallets", "shadow")}
allt = "\n".join(logs.values())
stalls = len(re.findall(r"rate limit", allt))
tb = {k: len(re.findall(r"Traceback", v)) for k, v in logs.items()}
locked = len(re.findall(r"database is locked", allt))
cycles = len(re.findall(r"Momentum cycle done", logs["scout"]))
alerts = sum(int(x) for x in re.findall(r"Momentum cycle done \| \d+ candidates \| (\d+) alerts", logs["scout"]))
def gt(v):
    n = re.findall(r"gt calls so far in this job: (\d+)", v)
    return max(map(int, n)) if n else 0
secs = [int(x) for x in re.findall(r"alerts \| (\d+)s ---", logs["scout"])]
pool_counts = re.findall(r"\[(solana|base|bsc|eth)\] (\d+) trending pools", logs["scout"])
chains_done = len({c for c, n in pool_counts})
empty = sorted({c for c, n in pool_counts if int(n) == 0})   # a chain that came back with no pools (data call failed after retries)
# the scanner is stopped at 480s. Warn if a scan was really cut off (fewer than 4 chains finished) or came within 25s of the limit.
slow = bool(secs and ((max(secs) >= 430 and chains_done < 3) or max(secs) >= 455))
failopen = len(re.findall(r"(ring check failed|ring trades failed|rugcheck failed|lp guard failed|honeypot check failed|bot-buying check could not run)", logs["scout"]))
died = 1 if (tb["scout"] or cycles == 0) else 0
db.execute("INSERT INTO run_health VALUES (?,?,?,?,?,?,?,?,?,?,?)", (time.time(), stalls, sum(tb.values()), locked, cycles, alerts,
           gt(logs["scout"]), gt(logs["follow"]), gt(logs["shadow"]), gt(logs["wallets"]), died))
db.commit()
print(f"pools per chain (last scan): { {c: n for c, n in pool_counts[-4:]} } | empty chains: {empty}")
print(f"scan seconds: {secs} | safety checks that could not run: {failopen}")
print(f"health: stalls {stalls}, tracebacks {tb}, locked {locked}, cycles {cycles}, gt calls scout/follow/shadow/wallets "
      f"{gt(logs['scout'])}/{gt(logs['follow'])}/{gt(logs['shadow'])}/{gt(logs['wallets'])}")
problems = []
if cycles == 0: problems.append("the scanner did not finish a scan in this run")
if tb["scout"]: problems.append("the scanner crashed with an error")
if empty: problems.append("no trending coins came back for " + ", ".join(empty) + " (GeckoTerminal not answering), so that chain was not scanned in at least one scan")
if failopen >= 8: problems.append(f"{failopen} safety checks could not run this round (data services not answering), so some coins passed without those checks")
if slow: problems.append(f"a scan took {max(secs)} seconds (limit 480) and only {chains_done} of 3 chains finished" if chains_done < 3 else f"a scan took {max(secs)} seconds, within 25 seconds of the 480 second limit (all 3 chains still finished)")
recent = db.execute("SELECT COUNT(*), SUM(scout_died) FROM (SELECT scout_died FROM run_health ORDER BY ts DESC LIMIT 3)").fetchone()
if recent[0] == 3 and (recent[1] or 0) >= 3: problems.append("3 runs in a row have failed")
tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
if problems and tok and chat and not db.execute("SELECT 1 FROM health_sent WHERE ts>?", (time.time() - 3 * 3600,)).fetchone():
    r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=20, data={"chat_id": chat,
        "text": "SCANNER HEALTH WARNING: " + "; ".join(problems) + ". The next run will try again by itself. If this repeats, send me a message."})
    if r.status_code == 200:
        db.execute("INSERT INTO health_sent VALUES (?)", (time.time(),)); db.commit()
