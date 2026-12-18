"""
Candidate outcome log: remembers EVERY pool the scanner looks at (rejected or passed),
with the reason, then follows its price. This is the dataset for judging the filters
and, later, for learning which signals matter.

  python candidates.py report     what happened to tokens, grouped by why they were rejected
"""
import calendar
import json
import sqlite3
import statistics
import sys
import time

SKIP_REASONS = {"pair"}          # not interesting: not a tradeable-quote pool
FOLLOW_FOR = 25 * 3600


def _tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS candidates (
        chain TEXT, pool TEXT, symbol TEXT, first_seen REAL, reason TEXT,
        price0 REAL, fdv0 REAL, liq0 REAL, age_h REAL, h1 REAL, h6 REAL, h24 REAL,
        vol1 REAL, buyers1 INTEGER, trades1 INTEGER, passed_at REAL, score REAL, risk REAL,
        PRIMARY KEY (chain, pool))""")
    db.execute("""CREATE TABLE IF NOT EXISTS candidate_prices (
        chain TEXT, pool TEXT, ts REAL, price_usd REAL, fdv REAL, liquidity REAL)""")
    db.execute("CREATE INDEX IF NOT EXISTS cp_idx ON candidate_prices (chain, pool, ts)")


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def log_candidate(db, chain, pool, a, reason, now, info=None):
    """Called by the scanner for every pool. Never raises."""
    try:
        _tables(db)
        try:
            created = calendar.timegm(time.strptime(a["pool_created_at"], "%Y-%m-%dT%H:%M:%SZ"))
            age_h = (now - created) / 3600
        except Exception:
            age_h = None
        if reason in SKIP_REASONS:
            return
        if reason == "age" and (age_h is None or age_h > 30 * 24):
            return                      # old established tokens are not candidates
        name = (a.get("name") or "?").split(" / ")[0]
        price = _num(a.get("base_token_price_usd"))
        if not price:
            return
        tx = (a.get("transactions") or {}).get("h1") or {}
        pc = a.get("price_change_percentage") or {}
        vols = a.get("volume_usd") or {}
        db.execute("""INSERT OR IGNORE INTO candidates
            (chain, pool, symbol, first_seen, reason, price0, fdv0, liq0, age_h, h1, h6, h24,
             vol1, buyers1, trades1) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (chain, pool, name, now, reason, price, _num(a.get("fdv_usd")),
                    _num(a.get("reserve_in_usd")), age_h, _num(pc.get("h1")), _num(pc.get("h6")),
                    _num(pc.get("h24")), _num(vols.get("h1")), int(tx.get("buyers") or 0),
                    int(tx.get("buys") or 0) + int(tx.get("sells") or 0)))
        if reason == "passed" and info:
            db.execute("UPDATE candidates SET passed_at = COALESCE(passed_at, ?), score = ?, risk = ? "
                       "WHERE chain = ? AND pool = ?", (now, info.get("score"), info.get("risk"), chain, pool))
        db.commit()
    except Exception as e:
        print("candidate log failed:", type(e).__name__)


def due_pools(db, now, cap=90):
    """Pools whose price should be sampled now: every 15 min in the first 2 h, hourly after."""
    _tables(db)
    rows = db.execute("""
        SELECT c.chain, c.pool, c.first_seen,
               (SELECT MAX(ts) FROM candidate_prices p WHERE p.chain = c.chain AND p.pool = c.pool)
        FROM candidates c WHERE c.first_seen > ?""", (now - FOLLOW_FOR,)).fetchall()
    due = []
    for chain, pool, t0, last in rows:
        gap = 900 if now - t0 < 2 * 3600 else 3600
        if last is None or now - last >= gap - 60:
            due.append((last or 0, chain, pool))
    due.sort()
    return [(c, p) for _, c, p in due[:cap]]


def _report_start():
    """Dec 18: reports and the page count only things from page_start.txt on; the database keeps all history."""
    try:
        return float(open("page_start.txt").read().strip())
    except Exception:
        return 0.0


def outcomes(db):
    """Per candidate: price ratios at about 1h / 6h / 24h after first seen, best and worst ratio."""
    _tables(db)
    cands = db.execute("SELECT chain, pool, symbol, first_seen, reason, price0, fdv0, passed_at "
                       "FROM candidates WHERE first_seen >= ?", (_report_start(),)).fetchall()
    out = []
    for chain, pool, sym, t0, reason, p0, fdv0, passed_at in cands:
        samples = db.execute("SELECT ts, price_usd FROM candidate_prices WHERE chain=? AND pool=? "
                             "AND price_usd > 0 AND ts > ? ORDER BY ts", (chain, pool, t0)).fetchall()
        samples = [(t, p) for t, p in samples if not p0 or p / p0 < 300]   # ignore impossible jumps
        if not samples or not p0:
            out.append(dict(chain=chain, sym=sym, reason=reason, fdv0=fdv0, r={}, best=None,
                            worst=None, passed=bool(passed_at), n=0))
            continue
        r = {}
        for h in (1, 6, 24):
            for ts, p in samples:
                if t0 + h * 3600 * 0.8 <= ts <= t0 + h * 3600 * 1.6:
                    r[h] = p / p0
                    break
        ratios = [p / p0 for _, p in samples]
        out.append(dict(chain=chain, sym=sym, reason=reason, fdv0=fdv0, r=r, best=max(ratios),
                        worst=min(ratios), passed=bool(passed_at), n=len(samples)))
    return out


def report_data(db):
    groups = {}
    for o in outcomes(db):
        groups.setdefault(o["reason"], []).append(o)
    rows = []
    for reason, items in groups.items():
        tracked = [i for i in items if i["n"]]
        def med(h):
            v = [i["r"][h] - 1 for i in tracked if h in i["r"]]
            return statistics.median(v) * 100 if len(v) >= 3 else None
        rows.append(dict(
            reason=reason, seen=len(items), tracked=len(tracked),
            m1=med(1), m6=med(6), m24=med(24),
            ran2x=sum(1 for i in tracked if i["best"] >= 2),
            dead=sum(1 for i in tracked if i["worst"] <= 0.3),
            later_passed=sum(1 for i in items if i["passed"] and i["reason"] != "passed")))
    rows.sort(key=lambda r: -r["seen"])
    return rows


def _f(x):
    return "   -" if x is None else f"{x:+.0f}%"


def report():
    db = sqlite3.connect("tokens.db", timeout=120)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=120000")
    rows = report_data(db)
    if not rows:
        print("No candidates logged yet.")
        return
    print("WHAT HAPPENED TO TOKENS THE SCANNER LOOKED AT (from the moment we first saw them)\n")
    print(f"{'Rejected for':16}{'Seen':>6}{'Priced':>8}{'1h':>7}{'6h':>7}{'24h':>7}{'2x+':>5}{'-70%':>6}")
    for r in rows:
        print(f"{r['reason']:16}{r['seen']:>6}{r['tracked']:>8}{_f(r['m1']):>7}{_f(r['m6']):>7}"
              f"{_f(r['m24']):>7}{r['ran2x']:>5}{r['dead']:>6}")
    print("\n1h/6h/24h = median price change after first seen (needs 3+ tokens). "
          "2x+ = reached double at some point. -70% = fell 70%+ at some point.")


if __name__ == "__main__":
    report()
