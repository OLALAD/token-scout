import calendar
import sqlite3
import sys
import time

MIN_BUYERS = 30
MIN_TRADES = 30
MIN_BUY_RATIO = 0.5
MIN_CHANGE_1H = 5
MIN_AVG_TRADE = 3.0
MIN_LIQ_FLOOR = 2000
MIN_FDV_FLOOR = 1000
SMALL_FDV = 20_000
MAX_AGE_DAYS = 30


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def make_table(db):
    db.execute("""CREATE TABLE IF NOT EXISTS near_miss (
        chain TEXT, pool TEXT, symbol TEXT, ts REAL, reason TEXT, fdv REAL,
        liq REAL, age_h REAL, buyers INTEGER, buys INTEGER, sells INTEGER,
        vol1 REAL, h1 REAL, price REAL)""")


def log_near_miss(db, network, pool, a, reason, now):
    if reason not in ("mcap", "liquidity", "age"):
        return
    try:
        fdv = num(a.get("fdv_usd"))
        liq = num(a.get("reserve_in_usd"))
        created = calendar.timegm(
            time.strptime(a["pool_created_at"], "%Y-%m-%dT%H:%M:%SZ"))
        age_h = (now - created) / 3600
        if age_h > MAX_AGE_DAYS * 24:
            return
        if reason == "mcap" and not (MIN_FDV_FLOOR <= fdv < SMALL_FDV):
            return
        if fdv < MIN_FDV_FLOOR or liq < MIN_LIQ_FLOOR:
            return
        tx = (a.get("transactions") or {}).get("h1") or {}
        buys, sells = int(tx.get("buys") or 0), int(tx.get("sells") or 0)
        buyers = int(tx.get("buyers") or 0)
        trades = buys + sells
        vol1 = num((a.get("volume_usd") or {}).get("h1"))
        h1 = num((a.get("price_change_percentage") or {}).get("h1"))
        if trades < MIN_TRADES or buyers < MIN_BUYERS:
            return
        if buys / trades < MIN_BUY_RATIO or h1 < MIN_CHANGE_1H:
            return
        if vol1 / trades < MIN_AVG_TRADE:
            return
        symbol = (a.get("name") or "?").split(" / ")[0]
        make_table(db)
        db.execute("INSERT INTO near_miss VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (network, pool, symbol, now, reason, fdv, liq, age_h, buyers,
                    buys, sells, vol1, h1, num(a.get("base_token_price_usd"))))
    except Exception:
        pass


def report():
    db = sqlite3.connect("tokens.db", timeout=30)
    make_table(db)
    pools = db.execute("SELECT DISTINCT chain, pool FROM near_miss").fetchall()
    if not pools:
        print("No near-misses recorded yet. Keep the scanner running.")
        return
    rows = []
    for chain, pool in pools:
        nm = db.execute("SELECT symbol, ts, reason, fdv, price, buyers FROM near_miss "
                        "WHERE chain = ? AND pool = ? ORDER BY ts", (chain, pool)).fetchall()
        try:
            ml = db.execute("SELECT ts, price_usd FROM momentum_log "
                            "WHERE chain = ? AND pool = ? ORDER BY ts", (chain, pool)).fetchall()
        except sqlite3.OperationalError:
            ml = []
        points = [(r[1], r[4]) for r in nm if r[4]] + [(t, p) for t, p in ml if p]
        points.sort()
        if len(points) < 1:
            continue
        symbol, t0, reason, fdv0, p0, buyers0 = nm[0]
        if not p0:
            continue
        prices = [p for _, p in points]
        rows.append({
            "symbol": symbol, "chain": chain, "first": t0, "reason": reason,
            "fdv": fdv0, "buyers": buyers0, "last_ts": points[-1][0],
            "last": prices[-1] / p0, "best": max(prices) / p0,
            "worst": min(prices) / p0, "later": bool(ml),
            "n": len(points)})
    rows.sort(key=lambda r: -r["best"])
    print(f"NEAR-MISS TOKENS: {len(rows)} strong tokens that were below a size or age floor\n")
    print(f"{'Token':<14}{'Chain':<8}{'First seen':<13}{'Mcap then':>11}{'Why missed':>11}"
          f"{'Buyers':>8}{'Best':>8}{'Last':>8}  Passed later?")
    for r in rows[:30]:
        print(f"{r['symbol'][:13]:<14}{r['chain']:<8}"
              f"{time.strftime('%m-%d %H:%M', time.localtime(r['first'])):<13}"
              f"{'$' + format(round(r['fdv']), ','):>11}{r['reason']:>11}{r['buyers']:>8}"
              f"{(r['best'] - 1) * 100:>+7.0f}%{(r['last'] - 1) * 100:>+7.0f}%"
              f"  {'yes' if r['later'] else 'no'}")
    n = len(rows)
    doubled = sum(1 for r in rows if r["best"] >= 2)
    halved = sum(1 for r in rows if r["last"] <= 0.5)
    up = sum(1 for r in rows if r["last"] > 1)
    print(f"\nOf {n} tokens: {doubled} reached 2x or more at some point, "
          f"{up} are above their first price now, {halved} are down 50% or more.")
    print("'Best' and 'Last' use only the times the scanner saw the token. Tokens that "
          "drop out of the feeds may simply have died, so 'Last' can look better than "
          "reality.")


if len(sys.argv) > 1 and sys.argv[1] == "report":
    report()
