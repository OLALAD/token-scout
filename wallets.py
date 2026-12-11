import sqlite3
import sys
import time
import calendar

import requests
import gtlimit

DB_FILE = "tokens.db"
GT = "https://api.geckoterminal.com/api/v2"
HEADERS = {"Accept": "application/json;version=20230302"}
CALL_GAP = 8
EVERY = 900
COLLECT_WINDOW = 3 * 3600
MIN_BETWEEN = 1500
WIN = 20
LOSS = -20

db = sqlite3.connect(DB_FILE, timeout=120)
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA busy_timeout=120000")
db.execute("""CREATE TABLE IF NOT EXISTS wallet_buys (
    chain TEXT, pool TEXT, wallet TEXT, ts REAL, usd REAL, tx TEXT,
    UNIQUE(chain, pool, tx))""")
db.execute("""CREATE TABLE IF NOT EXISTS wallet_collected (
    chain TEXT, pool TEXT, last_ts REAL, PRIMARY KEY(chain, pool))""")
db.commit()


def q(sql, params=()):
    try:
        return db.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def iso_to_ts(s):
    try:
        return calendar.timegm(time.strptime(str(s)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return 0


def get_json(url):
    for attempt in range(3):
        try:
            if "geckoterminal" in url:
                gtlimit.wait()
            r = requests.get(url, headers=HEADERS, timeout=20)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                print("rate limit reached, waiting 30s...")
                gtlimit.penalize(gtlimit.backoff(r, attempt))
            else:
                print("GeckoTerminal status:", r.status_code)
        except Exception as e:
            print("request failed:", type(e).__name__)
        time.sleep(2 ** attempt)
    return None


def collect_round():
    now = time.time()
    alerts = q("SELECT chain, pool, symbol FROM momentum_alerts WHERE sent_at > ?",
               (now - COLLECT_WINDOW,))
    done = 0
    for chain, pool, symbol in alerts:
        row = q("SELECT last_ts FROM wallet_collected WHERE chain = ? AND pool = ?",
                (chain, pool))
        if row and now - row[0][0] < MIN_BETWEEN:
            continue
        data = get_json(f"{GT}/networks/{chain}/pools/{pool}/trades")
        time.sleep(CALL_GAP)
        if not data:
            continue
        new = 0
        for t in data.get("data", []):
            a = t.get("attributes") or {}
            if a.get("kind") != "buy" or not a.get("tx_from_address"):
                continue
            cur = db.execute(
                "INSERT OR IGNORE INTO wallet_buys VALUES (?,?,?,?,?,?)",
                (chain, pool, a["tx_from_address"], iso_to_ts(a.get("block_timestamp")),
                 num(a.get("volume_in_usd")), a.get("tx_hash") or ""))
            new += cur.rowcount
        db.execute("INSERT OR REPLACE INTO wallet_collected VALUES (?,?,?)",
                   (chain, pool, now))
        db.commit()
        done += 1
        print(f"  {symbol} ({chain}): {new} new buys recorded")
    print(f"{time.strftime('%H:%M:%S')} checked {done} of {len(alerts)} recent alerts")


def short(w):
    return w if len(w) <= 13 else w[:6] + "..." + w[-6:]


def outcomes():
    res = {}
    for chain, pool, symbol, sent_at, entry in q(
            "SELECT chain, pool, symbol, sent_at, price_usd FROM momentum_alerts"):
        if not entry:
            continue
        row = q("SELECT price_usd FROM alert_prices WHERE chain = ? AND pool = ? "
                "AND ts > ? ORDER BY ts DESC LIMIT 1", (chain, pool, sent_at + 3600))
        if row and row[0][0]:
            res[(chain, pool)] = (symbol, (row[0][0] / entry - 1) * 100)
    return res


def report():
    res = outcomes()
    print(f"Tokens with a result at least 1 hour after the alert: {len(res)}")
    total = q("SELECT COUNT(*), COUNT(DISTINCT wallet) FROM wallet_buys")
    print(f"Recorded buys: {total[0][0]} from {total[0][1]} different wallets\n")
    wallets = {}
    for chain, pool, wallet, usd in q(
            "SELECT chain, pool, wallet, SUM(usd) FROM wallet_buys "
            "GROUP BY chain, pool, wallet"):
        if (chain, pool) in res:
            wallets.setdefault(wallet, []).append((res[(chain, pool)], usd))
    rows = []
    for w, items in wallets.items():
        if len(items) < 2:
            continue
        pcts = [r for (_, r), _u in items]
        wins = sum(1 for p in pcts if p >= WIN)
        losses = sum(1 for p in pcts if p <= LOSS)
        rows.append((wins - losses, wins, losses, len(items), sum(pcts) / len(pcts), w,
                     ", ".join(s for (s, _), _u in items)))
    if not rows:
        print("Not enough data yet. A wallet needs to appear in at least 2 tokens that "
              "have results. Keep 'collect' and the follower running for a few days.")
        return
    rows.sort(reverse=True)
    print(f"{'Wallet':<15}{'Tokens':>7}{'Wins':>6}{'Losses':>8}{'Avg result':>12}  Tokens")
    for score, wins, losses, n, avg, w, names in rows[:25]:
        print(f"{short(w):<15}{n:>7}{wins:>6}{losses:>8}{avg:>+11.0f}%  {names[:60]}")
    print(f"\nWin = token up {WIN}% or more since the alert, loss = down {-LOSS}% or more.")
    print("Careful: wallets that show up in many tokens are often trading bots, not"
          " smart people. Only trust a wallet after it has many results, and check it"
          " on a block explorer before following anything.")


if len(sys.argv) > 1 and sys.argv[1] == "report":
    report()
elif len(sys.argv) > 1 and sys.argv[1] == "collect":
    print("Wallet collector started. Press CTRL + C to stop.")
    try:
        while True:
            collect_round()
            time.sleep(EVERY)
    except KeyboardInterrupt:
        print("\nStopped.")
else:
    print("Use:  python wallets.py collect   or   python wallets.py report")