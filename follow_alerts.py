import sqlite3
import time

import requests
import gtlimit
import os
from dotenv import load_dotenv

load_dotenv('.env')

DB_FILE = "tokens.db"
GT = "https://api.geckoterminal.com/api/v2"
HEADERS = {"Accept": "application/json;version=20230302"}

EVERY = 180
FOLLOW_FOR = 48 * 3600
CALL_GAP = 8

db = sqlite3.connect(DB_FILE, timeout=120)
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA busy_timeout=120000")
db.execute(
    """CREATE TABLE IF NOT EXISTS alert_prices (
        chain TEXT, pool TEXT, ts REAL, price_usd REAL, fdv REAL, liquidity REAL
    )"""
)
db.execute("CREATE TABLE IF NOT EXISTS alert_peaks (chain TEXT, pool TEXT, high REAL, checked REAL, PRIMARY KEY (chain, pool))")
db.execute(
    """CREATE TABLE IF NOT EXISTS momentum_alerts (
        chain TEXT, pool TEXT, symbol TEXT, token TEXT, sent_at REAL,
        score REAL, risk REAL, price_usd REAL, fdv REAL
    )"""
)
db.execute(
    "CREATE TABLE IF NOT EXISTS exit_warnings (chain TEXT, pool TEXT, kind TEXT, "
    "sent_at REAL, PRIMARY KEY (chain, pool, kind))"
)
db.execute(
    "CREATE TABLE IF NOT EXISTS profit_alerts (chain TEXT, pool TEXT, kind TEXT, "
    "sent_at REAL, PRIMARY KEY (chain, pool, kind))"
)
db.commit()


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def get_json(url):
    for attempt in range(3):
        try:
            if "geckoterminal" in url:
                gtlimit.wait()
            r = requests.get(url, headers=HEADERS, timeout=20)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                print("GeckoTerminal rate limit reached, waiting 30s...")
                gtlimit.penalize(gtlimit.backoff(r, attempt))
            else:
                print("GeckoTerminal status:", r.status_code)
        except Exception as e:
            print("Request failed:", type(e).__name__)
        time.sleep(2 ** attempt)
    return None


def send_telegram(text):
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat:
        print(text)
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          data={"chat_id": chat, "text": text,
                                "disable_web_page_preview": "true"}, timeout=20)
        return r.status_code == 200
    except Exception as e:
        print("telegram failed:", type(e).__name__)
        return False


DEX_SLUG = {"solana": "solana", "eth": "ethereum", "base": "base", "bsc": "bsc"}
WARN_WINDOW = 24 * 3600


def pct(a, b):
    return (a / b - 1) * 100 if b else 0.0


def check_exits(now):
    alerts = db.execute(
        "SELECT chain, pool, symbol, sent_at, price_usd FROM momentum_alerts "
        "WHERE sent_at > ?", (now - WARN_WINDOW,)).fetchall()
    for chain, pool, symbol, sent_at, entry in alerts:
        if not entry:
            continue
        rows = db.execute(
            "SELECT price_usd, liquidity FROM alert_prices WHERE chain = ? AND pool = ? "
            "AND ts >= ? ORDER BY ts", (chain, pool, sent_at)).fetchall()
        prices = [r[0] for r in rows if r[0]]
        if not prices:
            continue
        cur = prices[-1]
        peak = max([entry] + prices)
        liqs = [r[1] for r in rows if r[1]]
        liq_now = liqs[-1] if liqs else 0
        liq_peak = max(liqs) if liqs else 0
        checks = []
        if cur <= peak * 0.5:
            checks.append(("drop50", "down 50% or more from its peak since the alert"))
        elif cur <= peak * 0.75:
            checks.append(("drop25", "down 25% or more from its peak since the alert"))
        elif peak >= entry * 1.2 and cur <= peak * 0.85:
            checks.append(("trail15", "fell 15% from its peak after being up 20% or more. Consider taking profit"))
        if liq_peak and liq_now <= liq_peak * 0.7:
            checks.append(("liq30", "liquidity fell 30% or more"))
        elif liq_peak and liq_now <= liq_peak * 0.85 and now - sent_at <= 3600:
            checks.append(("liq15", "liquidity fell 15% or more in the first hour. So far, every coin of ours that lost this much liquidity this early died"))
        for kind, why in checks:
            done = db.execute(
                "SELECT 1 FROM exit_warnings WHERE chain = ? AND pool = ? AND kind = ?",
                (chain, pool, kind)).fetchone()
            if done:
                continue
            text = (f"EXIT WARNING: {symbol} ({chain})\n"
                    f"Reason: {why}\n"
                    f"Since alert: {pct(cur, entry):+.0f}% | Best point: {pct(peak, entry):+.0f}%\n"
                    f"From peak: {pct(cur, peak):+.0f}%\n"
                    f"Liquidity: ${liq_now:,.0f} (highest seen ${liq_peak:,.0f})\n"
                    f"DexScreener: https://dexscreener.com/{DEX_SLUG.get(chain, chain)}/{pool}\n\n"
                    "This is a warning, not advice. Prices can fall further or recover.")
            # Claim first, then send (Dec 10): if the database was locked after sending, the same warning used to go out again every round.
            claim = [kind] + (["trail15"] if kind in ("drop25", "drop50") else []) + (["drop25"] if kind == "drop50" else []) + (["liq15"] if kind == "liq30" else [])
            try:
                for k in claim:
                    db.execute("INSERT OR IGNORE INTO exit_warnings VALUES (?,?,?,?)", (chain, pool, k, now))
                db.commit()
            except sqlite3.OperationalError:
                print("  exit warning skipped this round (database busy):", symbol)
                continue
            if send_telegram(text):
                print(f"  exit warning sent: {symbol} ({kind})")
            else:
                for k in claim:
                    db.execute("DELETE FROM exit_warnings WHERE chain=? AND pool=? AND kind=?", (chain, pool, k))
                db.commit()


PROFIT_LEVELS = [(200, "up200"), (100, "up100"), (60, "up60"), (30, "up30"), (20, "up20")]
PROFIT_WINDOW = 48 * 3600


def check_profits(now):
    """Telegram message when an alerted coin is up 20 / 30 / 60 / 100 / 200% from its alert price."""
    alerts = db.execute(
        "SELECT chain, pool, symbol, sent_at, price_usd FROM momentum_alerts "
        "WHERE sent_at > ?", (now - PROFIT_WINDOW,)).fetchall()
    for chain, pool, symbol, sent_at, entry in alerts:
        if not entry:
            continue
        rows = db.execute(
            "SELECT price_usd, fdv FROM alert_prices WHERE chain = ? AND pool = ? "
            "AND ts >= ? ORDER BY ts", (chain, pool, sent_at)).fetchall()
        rows = [r for r in rows if r[0]]
        if not rows:
            continue
        cur, fdv_now = rows[-1]
        gain = pct(cur, entry)
        reached = [(lvl, kind) for lvl, kind in PROFIT_LEVELS if gain >= lvl]
        if not reached:
            continue
        done = {k for (k,) in db.execute(
            "SELECT kind FROM profit_alerts WHERE chain = ? AND pool = ?", (chain, pool))}
        top_lvl, top_kind = reached[0]
        if top_kind in done:
            continue
        peak = max(r[0] for r in rows)
        text = (f"PROFIT MILESTONE: {symbol} ({chain}) is at {1 + gain / 100:.2f}x ({gain:+.0f}%) since the alert\n"
                f"Price now: {cur:.10f}".rstrip("0") + "\n"
                f"Market cap now: ${fdv_now:,.0f}\n"
                f"Best point so far: {peak / entry:.2f}x ({pct(peak, entry):+.0f}%)\n"
                f"DexScreener: https://dexscreener.com/{DEX_SLUG.get(chain, chain)}/{pool}\n\n"
                "Many alerted coins faded after a spike. Decide your own exit plan. "
                "This is information, not advice.")
        try:
            for lvl, kind in reached:
                db.execute("INSERT OR IGNORE INTO profit_alerts VALUES (?,?,?,?)",
                           (chain, pool, kind, now))
            db.commit()
        except sqlite3.OperationalError:
            print("  profit milestone skipped this round (database busy):", symbol)
            continue
        if send_telegram(text):
            print(f"  profit milestone sent: {symbol} ({top_kind})")
        else:
            for lvl, kind in reached:
                db.execute("DELETE FROM profit_alerts WHERE chain=? AND pool=? AND kind=?", (chain, pool, kind))
            db.commit()


def update_peaks(now, limit=3):
    """The price samples miss quick spikes between rounds. Read the real chart highs (max price since the alert)."""
    db.execute("CREATE TABLE IF NOT EXISTS watch_alerts (chain TEXT, pool TEXT, symbol TEXT, reason TEXT, sent_at REAL, price_usd REAL, fdv REAL, PRIMARY KEY (chain, pool))")
    rows = db.execute(
        "SELECT a.chain, a.pool, a.sent_at FROM (SELECT chain, pool, sent_at FROM momentum_alerts UNION ALL "
        "SELECT chain, pool, sent_at FROM watch_alerts) a LEFT JOIN alert_peaks k ON k.chain=a.chain AND k.pool=a.pool "
        "WHERE a.sent_at > ? AND COALESCE(k.checked, 0) < ? ORDER BY COALESCE(k.checked, 0) LIMIT ?",
        (now - FOLLOW_FOR, now - 900, limit)).fetchall()
    for chain, pool, sent in rows:
        minute = (now - sent) < 15 * 3600
        url = (f"{GT}/networks/{chain}/pools/{pool}/ohlcv/minute?aggregate={1 if minute else 5}"
               f"&limit={1000 if minute else 576}")
        data = get_json(url)
        time.sleep(CALL_GAP)
        if not data:
            continue
        try:
            highs = [c[2] for c in data["data"]["attributes"]["ohlcv_list"] if c[0] >= sent - 60 and c[2]]
        except Exception:
            continue
        if not highs:
            continue
        old = db.execute("SELECT high FROM alert_peaks WHERE chain=? AND pool=?", (chain, pool)).fetchone()
        best = max(highs + ([old[0]] if old and old[0] else []))
        db.execute("INSERT OR REPLACE INTO alert_peaks VALUES (?,?,?,?)", (chain, pool, best, now))
        db.commit()   # do not hold the write lock while waiting for the next chart request
    db.commit()


TRACKED_FILE = "tracked.txt"      # lines: chain pool SYMBOL token   (add a coin = add a line)
TRACK_COOLDOWN = 3600


def check_tracked(now):
    """Dec 13: watched-by-hand coins (tracked.txt). Saves a snapshot every round and sends ONE Telegram message per trigger per hour
    when the coin wakes up (buyers/volume/price) or when its liquidity falls. Display + notify only: no rules, no trading."""
    db.execute("CREATE TABLE IF NOT EXISTS tracked_log (chain TEXT, pool TEXT, ts REAL, price REAL, mcap REAL, liq REAL, buys1h INTEGER, sells1h INTEGER, vol1h REAL, vol24h REAL, h1 REAL, h6 REAL)")
    db.execute("CREATE TABLE IF NOT EXISTS tracked_msgs (chain TEXT, pool TEXT, kind TEXT, ts REAL)")
    try:
        lines = [l.split() for l in open(TRACKED_FILE) if l.strip() and not l.startswith("#")]
    except FileNotFoundError:
        return
    for parts in lines:
        if len(parts) < 3:
            continue
        chain, pool, sym = parts[0], parts[1], parts[2]
        token = parts[3] if len(parts) > 3 else ""
        try:
            d = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{DEX_SLUG.get(chain, chain)}/{pool}", timeout=20).json()
            p = (d.get("pairs") or [None])[0]
        except Exception as e:
            print("tracked fetch failed:", sym, type(e).__name__)
            continue
        if not p or not p.get("priceUsd"):
            continue
        tx = (p.get("txns") or {}).get("h1") or {}
        pc = p.get("priceChange") or {}
        vol = p.get("volume") or {}
        row = (chain, pool, now, num(p.get("priceUsd")), num(p.get("fdv")), num((p.get("liquidity") or {}).get("usd")),
               int(num(tx.get("buys"))), int(num(tx.get("sells"))), num(vol.get("h1")), num(vol.get("h24")), num(pc.get("h1")), num(pc.get("h6")))
        db.execute("INSERT INTO tracked_log VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", row)
        db.execute("DELETE FROM tracked_log WHERE ts<?", (now - 14 * 86400,))
        db.commit()
        first = db.execute("SELECT price FROM tracked_log WHERE chain=? AND pool=? ORDER BY ts LIMIT 1", (chain, pool)).fetchone()[0]
        liq_max = db.execute("SELECT MAX(liq) FROM tracked_log WHERE chain=? AND pool=? AND ts>?", (chain, pool, now - 6 * 3600)).fetchone()[0] or 0
        _, _, _, price, mcap, liq, buys, sells, v1, v24, h1, h6 = row
        avg_hour = v24 / 24 if v24 else 0
        triggers = []
        if buys >= 20 and buys >= 2 * max(sells, 1) and h1 >= 10:
            triggers.append(("MOMENTUM", f"{buys} buys vs {sells} sells in the last hour, price {h1:+.0f}% in 1h"))
        if v1 >= 5000 and avg_hour and v1 >= 5 * avg_hour:
            triggers.append(("VOLUME", f"1h volume ${v1:,.0f} is {v1 / avg_hour:.1f}x its normal hourly volume"))
        if price >= 1.5 * first:
            triggers.append(("UP", f"price is {price / first:.2f}x since tracking started"))
        if liq_max and liq < 0.7 * liq_max:
            triggers.append(("LIQUIDITY", f"liquidity fell from ${liq_max:,.0f} to ${liq:,.0f} (-{(1 - liq / liq_max) * 100:.0f}%) in the last 6 hours"))
        for kind, why in triggers:
            if db.execute("SELECT 1 FROM tracked_msgs WHERE chain=? AND pool=? AND kind=? AND ts>?", (chain, pool, kind, now - TRACK_COOLDOWN * (6 if kind == "UP" else 1))).fetchone():
                continue
            db.execute("INSERT INTO tracked_msgs VALUES (?,?,?,?)", (chain, pool, kind, now))   # claim first, so a crash cannot cause a repeat
            db.commit()
            text = (f"TRACKED COIN: {sym} ({chain}) - {kind}\n{why}\n\n"
                    f"Price ${price:.4g} | mcap ${mcap:,.0f} | liquidity ${liq:,.0f}\n"
                    f"Last hour: {buys} buys / {sells} sells | 24h volume ${v24:,.0f}\n"
                    + (f"CA: {token}\n" if token else "") +
                    f"Chart: https://dexscreener.com/{DEX_SLUG.get(chain, chain)}/{pool}\n\n"
                    "You asked to track this coin. Research only, not financial advice. Check liquidity and slippage before any trade.")
            if not send_telegram(text):
                db.execute("DELETE FROM tracked_msgs WHERE chain=? AND pool=? AND kind=? AND ts=?", (chain, pool, kind, now))
                db.commit()


def one_round():
    now = time.time()
    rows = db.execute(
        "SELECT DISTINCT chain, pool FROM momentum_alerts WHERE sent_at > ?",
        (now - FOLLOW_FOR,),
    ).fetchall()

    by_chain = {}
    for chain, pool in rows:
        by_chain.setdefault(chain, []).append(pool)

    saved = 0
    for chain, pools in by_chain.items():
        for i in range(0, len(pools), 30):
            batch = pools[i:i + 30]
            data = get_json(f"{GT}/networks/{chain}/pools/multi/" + ",".join(batch))
            time.sleep(CALL_GAP)
            if not data:
                continue
            for p in data.get("data", []):
                a = p.get("attributes") or {}
                if not a.get("address"):
                    continue
                db.execute(
                    "INSERT INTO alert_prices VALUES (?,?,?,?,?,?)",
                    (chain, a["address"], now) + __import__("pricefix").attrs_row(a, db, "alert_prices", chain))
                saved += 1
            db.commit()   # release the write lock before the next (slow, rate-limited) API call
    db.commit()
    try:
        update_peaks(now)
    except Exception as e:
        print("peak update failed:", type(e).__name__)
    check_exits(now)
    check_profits(now)
    try:
        check_tracked(now)
    except Exception as e:
        print('tracked check failed:', type(e).__name__)
    print(f"{time.strftime('%H:%M:%S')} following {len(rows)} alerted pools, "
          f"saved {saved} prices")


print("Alert follower started. Press CTRL + C to stop.")
try:
    while True:
        try:
            one_round()
        except sqlite3.OperationalError as e:   # database busy: skip this round, keep following
            print("round skipped (database busy):", e)
            try: db.rollback()
            except Exception: pass
        time.sleep(EVERY)
except KeyboardInterrupt:
    print("\nStopped.")