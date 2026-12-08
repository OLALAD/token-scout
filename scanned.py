"""scanned.py (read-only): every coin the scanner took a close look at in the last 5 hours, and what happened to it."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
now = time.time(); since = now - 5*3600
print([c[1] for c in db.execute("PRAGMA table_info(candidates)")])
cs = db.execute("SELECT chain,pool,symbol,first_seen,age_h,h1,h24,fdv,liq FROM candidates WHERE first_seen>? ORDER BY first_seen", (since,)).fetchall() if "symbol" in [c[1] for c in db.execute("PRAGMA table_info(candidates)")] else []
sk = {(r[0], r[1]): r for r in db.execute("SELECT chain,pool,symbol,reason,first_seen FROM shadow WHERE first_seen>?", (since,))}
al = {(r[0], r[1]): r for r in db.execute("SELECT chain,pool,symbol,sent_at FROM momentum_alerts WHERE sent_at>?", (since,))}
print("candidates:", len(cs), "| skipped (shadow):", len(sk), "| alerts:", len(al))
print("== skipped, oldest first")
for k, r in sorted(sk.items(), key=lambda kv: kv[1][4]):
    ps = db.execute("SELECT price_usd FROM shadow_prices WHERE chain=? AND pool=? AND price_usd>1e-12 ORDER BY ts", k).fetchall()
    d = db.execute("SELECT price_usd,fdv,liq FROM shadow WHERE chain=? AND pool=?", k).fetchone()
    mv = f"{ps[-1][0]/d[0]:.2f}x since" if ps and d[0] else "no later price"
    print(f"{T(r[4])} {r[2][:11]:11} {r[0]:7} {r[3][:26]:26} mcap {(d[1] or 0)/1000:5.0f}k liq {(d[2] or 0)/1000:4.0f}k  {mv}")
print("== alerted")
for k, r in al.items(): print(T(r[3]), r[2], r[0])
