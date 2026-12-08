"""ruleeffect.py (read-only): what did each skip rule block, and how did those coins do afterwards? plus alerts and warnings since Dec 8."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
now = time.time()
print("== alerts in last 24h / 48h:", db.execute("SELECT SUM(sent_at>?),SUM(sent_at>?) FROM momentum_alerts", (now-86400, now-172800)).fetchone())
print("== newest alerts:")
for r in db.execute("SELECT symbol,chain,sent_at FROM momentum_alerts ORDER BY sent_at DESC LIMIT 6"): print("  ", r[0], r[1], T(r[2]))
print("== skips by reason, last 24h:")
for r in db.execute("SELECT reason,COUNT(*) FROM shadow WHERE first_seen>? GROUP BY reason ORDER BY 2 DESC", (now-86400,)): print("  ", r)
print("== exit warnings last 24h:")
try:
    for r in db.execute("SELECT kind,COUNT(*) FROM exit_warnings WHERE ts>? GROUP BY kind", (now-86400,)): print("  ", r)
except Exception as e:
    try:
        cols=[c[1] for c in db.execute("PRAGMA table_info(exit_warnings)")]; print("  cols", cols)
        for r in db.execute("SELECT * FROM exit_warnings ORDER BY rowid DESC LIMIT 8"): print("  ", r)
    except Exception as e2: print("  ", e2)
for reason in ("too young", "no big run", "repeat wallets", "creator risk", "safety check"):
    rows = db.execute("SELECT chain,pool,symbol,first_seen,price_usd FROM shadow WHERE reason LIKE ? AND price_usd>0 AND first_seen>? ORDER BY first_seen", (reason+"%", now-3*86400)).fetchall()
    res = []
    for ch, pool, sym, t0, p0 in rows:
        ps = db.execute("SELECT price_usd FROM shadow_prices WHERE chain=? AND pool=? AND ts>=? AND price_usd>1e-12 ORDER BY ts", (ch, pool, t0)).fetchall()
        if ps: res.append((sym, ch, t0, max(p[0] for p in ps)/p0, ps[-1][0]/p0))
    print(f"== {reason}: {len(rows)} skipped in 3d, {len(res)} tracked after")
    for sym, ch, t0, hi, last in res[-8:]: print(f"   {sym[:10]:10} {ch:7} {T(t0)} best {hi:4.2f}x last {last:4.2f}x")
    if res: print(f"   -> {sum(1 for r in res if r[4]>=1)} ended above 1x, {sum(1 for r in res if r[4]<0.3)} dead")
