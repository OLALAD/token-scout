"""scanned.py (read-only): coins the scanner looked at in the last 6h and what happened to each."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
now = time.time()
cols = [c[1] for c in db.execute("PRAGMA table_info(candidates)")]
print("candidate cols:", cols)
rows = db.execute("SELECT chain,pool,symbol,first_seen,age_h,h1,h6,h24,reason FROM candidates WHERE first_seen>? ORDER BY first_seen DESC", (now-6*3600,)).fetchall()
alerted = {(r[0], r[1]) for r in db.execute("SELECT chain,pool FROM momentum_alerts")}
skipped = {(r[0], r[1]): r[2] for r in db.execute("SELECT chain,pool,reason FROM shadow")}
print(len(rows), "coins first seen in last 6h (local time)")
for ch, pool, sym, t, age, h1, h6, h24, why in rows:
    st = "ALERTED" if (ch, pool) in alerted else ("skipped: " + skipped[(ch, pool)] if (ch, pool) in skipped else "rejected at first look: " + str(why))
    f = lambda x: "n/a" if x is None else f"{x:+.0f}%"
    print(f"{T(t)} {(sym or '?')[:10]:10} {ch[:3]} age {('n/a' if age is None else f'{age:.1f}h'):>6} 1h {f(h1):>6} 6h {f(h6):>7} 24h {f(h24):>7}  {st}")
