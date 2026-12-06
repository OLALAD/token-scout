"""What did the rules block since the risk limit changed (05:30 UTC, 06:30 Lagos)?"""
import sqlite3, time, calendar
db = sqlite3.connect("tokens.db")
t0 = calendar.timegm((2026, 12, 6, 5, 30, 0))
rows = db.execute("SELECT chain, pool, symbol, reason, first_seen, price_usd, fdv, score, risk FROM shadow "
                  "WHERE first_seen>=? ORDER BY first_seen", (t0,)).fetchall()
print("skipped since the change:", len(rows))
by = {}
for chain, pool, sym, reason, ts, p0, fdv, score, risk in rows:
    px = [r[0] for r in db.execute("SELECT price_usd FROM shadow_prices WHERE chain=? AND pool=? AND ts>? ORDER BY ts", (chain, pool, ts)) if r[0]]
    peak = max(px) / p0 if px and p0 else None
    now = px[-1] / p0 if px and p0 else None
    by.setdefault(reason, []).append(sym)
    print(f"{time.strftime('%H:%M', time.gmtime(ts))} {sym[:10]:10} {chain[:5]:5} {reason[:26]:26} mcap {fdv or 0:>8.0f} score {score or 0:.0f} risk {risk or 0:.0f} peak {peak or 0:.2f}x now {now or 0:.2f}x")
print({k: len(v) for k, v in by.items()})
print("\nalerts since change:", db.execute("SELECT count(*) FROM momentum_alerts WHERE sent_at>=?", (t0,)).fetchone()[0])
print("candidates that passed filters since change:")
for r in db.execute("SELECT symbol, chain, reason, score, risk FROM candidates WHERE first_seen>=? AND reason IN ('passed','lowcap rules')", (t0,)):
    print(" ", r)
print("candidate reasons since change:")
for r in db.execute("SELECT reason, count(*) FROM candidates WHERE first_seen>=? GROUP BY reason ORDER BY 2 DESC", (t0,)):
    print(" ", r)
