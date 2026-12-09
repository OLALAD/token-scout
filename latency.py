"""latency.py (read-only): for every alert, how long between the scanner FIRST seeing the coin and the alert, and how much the price moved in between. Also how much of the peak was already gone at the alert."""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = []
for ch, pool, sym, sent, p0 in db.execute("SELECT chain,pool,symbol,sent_at,price_usd FROM momentum_alerts WHERE price_usd>0 ORDER BY sent_at"):
    c = db.execute("SELECT first_seen, price0, passed_at FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    ap = db.execute("SELECT price_usd FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)).fetchall()
    peak = max([p[0] for p in ap if p[0]] + [p0])
    try:
        r = db.execute("SELECT high FROM alert_peaks WHERE chain=? AND pool=?", (ch, pool)).fetchone()
        if r and r[0]: peak = max(peak, r[0])
    except Exception: pass
    if not c or not c[0] or not c[1]: continue
    seen, p_seen = c[0], c[1]
    mins = (sent - seen) / 60
    moved = p0 / p_seen - 1
    rows.append((sym, seen, sent, mins, moved, peak / p0, peak / p_seen))
    print(f"{sym[:10]:10} first seen {T(seen)} alert {T(sent)} ({mins:5.0f} min later) | price moved {moved:+5.0%} before the alert | peak after alert {peak/p0:.2f}x (from first sight {peak/p_seen:.2f}x)")
if rows:
    print(f"\n{len(rows)} alerts. Median wait from first sight to alert: {st.median(r[3] for r in rows):.0f} min | median move before the alert: {st.median(r[4] for r in rows):+.0%} | median peak after alert {st.median(r[5] for r in rows):.2f}x vs from first sight {st.median(r[6] for r in rows):.2f}x")
    print("alerts that waited over 30 min after first sight:", sum(1 for r in rows if r[3] > 30), "| over 60 min:", sum(1 for r in rows if r[3] > 60))
