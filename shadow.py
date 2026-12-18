"""
Shadow tracking: remembers tokens the scanner WOULD have alerted on but skipped,
follows their price, and reports what happened (did the rule save you, or block a winner?).
  python shadow.py follow   -> background loop (price every 15 min for 48 h)
  python shadow.py report   -> results by skip reason
"""
import sqlite3
import statistics
import sys
import time

import requests
import gtlimit

DB_FILE = "tokens.db"
GT = "https://api.geckoterminal.com/api/v2"
HEADERS = {"Accept": "application/json;version=20230302"}
EVERY = 900
FOLLOW_FOR = 48 * 3600
CALL_GAP = 8


def _tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS shadow (
        chain TEXT, pool TEXT, symbol TEXT, reason TEXT, first_seen REAL,
        price_usd REAL, fdv REAL, liq REAL, score REAL, risk REAL,
        PRIMARY KEY (chain, pool))""")
    db.execute("""CREATE TABLE IF NOT EXISTS shadow_prices (
        chain TEXT, pool TEXT, ts REAL, price_usd REAL, fdv REAL, liquidity REAL)""")


def shadow_log(db, chain, pool, info, reason, now):
    try:
        _tables(db)
        db.execute(
            """INSERT INTO shadow VALUES (?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(chain, pool) DO UPDATE SET reason = excluded.reason
               WHERE shadow.reason = 'risk above limit'""",
            (chain, pool, info.get("symbol"), reason, now, info.get("price"),
             info.get("fdv"), info.get("liq"), info.get("score"), info.get("risk")))
        db.commit()
    except Exception as e:
        print("shadow log failed:", type(e).__name__)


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
                print("rate limit, waiting 30s...")
                gtlimit.penalize(gtlimit.backoff(r, attempt))
        except Exception as e:
            print("Request failed:", type(e).__name__)
        time.sleep(2 ** attempt)
    return None


def follow():
    db = sqlite3.connect(DB_FILE, timeout=120)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=120000")
    _tables(db)
    db.commit()
    print("Shadow follower started. Press CTRL + C to stop.")
    while True:
        now = time.time()
        rows = db.execute("SELECT chain, pool FROM shadow WHERE first_seen > ?",
                          (now - FOLLOW_FOR,)).fetchall()
        by_chain = {}
        for chain, pool in rows:
            by_chain.setdefault(chain, []).append(pool)
        saved = 0
        for chain, pools in by_chain.items():
            for i in range(0, len(pools), 30):
                data = get_json(f"{GT}/networks/{chain}/pools/multi/" + ",".join(pools[i:i + 30]))
                time.sleep(CALL_GAP)
                if not data:
                    continue
                for p in data.get("data", []):
                    a = p.get("attributes") or {}
                    if a.get("address"):
                        db.execute("INSERT INTO shadow_prices VALUES (?,?,?,?,?,?)",
                                   (chain, a["address"], now) + __import__("pricefix").attrs_row(a, db, "shadow_prices", chain))
                        saved += 1
        db.commit()
        saved_c = 0
        try:
            import candidates
            due = candidates.due_pools(db, now)
            by_c = {}
            for chain, pool in due:
                by_c.setdefault(chain, []).append(pool)
            for chain, pools in by_c.items():
                for i in range(0, len(pools), 30):
                    data = get_json(f"{GT}/networks/{chain}/pools/multi/" + ",".join(pools[i:i + 30]))
                    time.sleep(CALL_GAP)
                    if not data:
                        continue
                    for p in data.get("data", []):
                        a = p.get("attributes") or {}
                        if a.get("address"):
                            db.execute("INSERT INTO candidate_prices VALUES (?,?,?,?,?,?)",
                                       (chain, a["address"], now) + __import__("pricefix").attrs_row(a, db, "candidate_prices", chain))
                            saved_c += 1
            db.commit()
        except Exception as e:
            print("candidate follow failed:", type(e).__name__)
        try:
            from ringcheck import mark_faded
            mark_faded(db)
        except Exception as e:
            print("ring marks failed:", type(e).__name__)
        print(f"{time.strftime('%H:%M:%S')} shadow: following {len(rows)} skipped pools, saved {saved}; "
              f"candidates priced: {saved_c}")
        time.sleep(EVERY)


def report():
    db = sqlite3.connect(DB_FILE, timeout=120)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=120000")
    _tables(db)
    rows = db.execute("SELECT chain, pool, symbol, reason, first_seen, price_usd, fdv, liq FROM shadow WHERE reason = 'creator risk' AND first_seen >= ? ORDER BY first_seen", (_report_start(),)).fetchall()
    if not rows:
        print("No skipped tokens recorded yet. Let the scanner run.")
        return
    groups = {}
    for chain, pool, sym, reason, t0, p0, fdv, liq in rows:
        px = db.execute("SELECT price_usd, liquidity FROM shadow_prices WHERE chain=? AND pool=? AND ts>? ORDER BY ts",
                        (chain, pool, t0)).fetchall()
        px = [(a, b) for a, b in px if a > 0]
        if not p0 or not px:
            groups.setdefault(reason, []).append((sym, fdv, None, None, None))
            continue
        px = [(a, b) for a, b in px if a / p0 < 300]     # ignore impossible jumps (bad data)
        if not px:
            groups.setdefault(reason, []).append((sym, fdv, None, None, None))
            continue
        best = max(a for a, _ in px) / p0
        last = px[-1][0] / p0
        liq_drop = (px[-1][1] / liq) if liq and px[-1][1] else None
        groups.setdefault(reason, []).append((sym, fdv, best, last, liq_drop))
    print("SKIPPED TOKENS: what happened after the scanner blocked them\n")
    for reason, items in sorted(groups.items()):
        done = [i for i in items if i[2] is not None]
        print(f"== {reason}: {len(items)} tokens, {len(done)} with price data")
        if done:
            ran = sum(1 for i in done if i[2] >= 2)
            dead = sum(1 for i in done if i[3] <= 0.3)
            print(f"   ran 2x+ at some point: {ran}   |   down 70%+ now: {dead}   |   median now: {statistics.median(i[3] for i in done):.2f}x")
            for sym, fdv, best, last, ld in sorted(done, key=lambda i: -i[2])[:5]:
                print(f"     {sym:10} mcap then ${fdv or 0:>10,.0f}   best {best:5.2f}x   now {last:5.2f}x")
        print()
    print("Reading it: if most blocked tokens are down 70%+, the rule is saving you.")
    print("If many ran 2x+, the rule may be too strict. Small samples: wait for 15+ per rule.")


def _report_start():
    """Dec 18: reports and the page count only things from page_start.txt on; the database keeps all history."""
    try:
        return float(open("page_start.txt").read().strip())
    except Exception:
        return 0.0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "follow":
        try:
            follow()
        except KeyboardInterrupt:
            print("Stopped.")
    else:
        report()
