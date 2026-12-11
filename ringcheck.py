"""Repeat-wallet check.

Wallets that were busy in two or more of OUR alerted coins that later faded (drop of 50% or a
30% liquidity fall) are 'repeat wallets'. If a new coin is full of them, we skip it or add risk.
Data comes from the free GeckoTerminal trades endpoint (last ~300 trades of a pool)."""
import calendar
import time

import requests

import gtlimit

GT = "https://api.geckoterminal.com/api/v2"
HEADERS = {"Accept": "application/json;version=20230302"}
CALL_GAP = 0.5   # spacing is now handled by the shared limiter
MIN_TRADES = 3            # a wallet with this many trades in the last 300 counts as 'busy'
BIG_SELL_USD = 150        # or one sell this large
MIN_FADED_POOLS = 2       # a wallet must be busy in this many faded alerted coins


def ensure(db):
    db.execute("CREATE TABLE IF NOT EXISTS wallet_marks (wallet TEXT, chain TEXT, pool TEXT, "
               "PRIMARY KEY (wallet, chain, pool))")
    db.execute("CREATE TABLE IF NOT EXISTS marks_done (chain TEXT, pool TEXT, ts REAL, "
               "PRIMARY KEY (chain, pool))")


def fetch_trades(chain, pool):
    for attempt in range(3):
        try:
            gtlimit.wait()
            r = requests.get(f"{GT}/networks/{chain}/pools/{pool}/trades", headers=HEADERS, timeout=20)
            if r.status_code == 200:
                out = []
                for t in r.json().get("data", []):
                    a = t.get("attributes") or {}
                    w = a.get("tx_from_address")
                    if w:
                        try:
                            usd = float(a.get("volume_in_usd") or 0)
                        except (TypeError, ValueError):
                            usd = 0.0
                        out.append((a.get("kind"), w, usd))
                return out
            if r.status_code == 429:
                gtlimit.penalize(gtlimit.backoff(r, attempt))
        except Exception as e:
            print("ring trades failed:", type(e).__name__)
        time.sleep(1)
    return None


def busy_wallets(trades):
    count, big = {}, set()
    for kind, w, usd in trades:
        count[w] = count.get(w, 0) + 1
        if kind == "sell" and usd >= BIG_SELL_USD:
            big.add(w)
    return {w for w, n in count.items() if n >= MIN_TRADES} | big


def mark_faded(db, limit=2):
    """Record the busy wallets of alerted coins that faded. Called every few minutes by the follower."""
    ensure(db)
    rows = db.execute(
        "SELECT DISTINCT a.chain, a.pool, a.symbol FROM momentum_alerts a "
        "JOIN exit_warnings w ON w.chain = a.chain AND w.pool = a.pool AND w.kind IN ('drop50', 'liq30') "
        "WHERE NOT EXISTS (SELECT 1 FROM marks_done m WHERE m.chain = a.chain AND m.pool = a.pool) "
        "ORDER BY a.sent_at DESC LIMIT ?", (limit,)).fetchall()
    for chain, pool, symbol in rows:
        trades = fetch_trades(chain, pool)
        time.sleep(CALL_GAP)
        if trades is None:
            continue
        ws = busy_wallets(trades)
        for w in ws:
            db.execute("INSERT OR IGNORE INTO wallet_marks VALUES (?,?,?)", (w, chain, pool))
        db.execute("INSERT OR REPLACE INTO marks_done VALUES (?,?,?)", (chain, pool, time.time()))
        db.commit()
        print(f"  ring marks: {symbol} ({chain}) {len(ws)} busy wallets recorded")


def repeat_wallets(db, chain, pool):
    """Returns the list of repeat wallets that are busy in this pool (empty if none / on failure)."""
    ensure(db)
    trades = fetch_trades(chain, pool)
    time.sleep(CALL_GAP)
    if not trades:
        return []
    ws = busy_wallets(trades)
    bad = []
    for w in ws:
        n = db.execute("SELECT COUNT(DISTINCT pool) FROM wallet_marks WHERE wallet=? AND chain=? AND pool!=?",
                       (w, chain, pool)).fetchone()[0]
        if n >= MIN_FADED_POOLS:
            bad.append(w)
    return bad
