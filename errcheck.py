"""errcheck.py (read-only): errors in run_health (24h) + coins blocked by the owner-balance rule."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
for t in ("run_health",):
    cols = [c[1] for c in db.execute(f"PRAGMA table_info({t})")]; print("run_health cols:", cols)
    tc = "ts" if "ts" in cols else cols[0]
    for r in db.execute(f"SELECT * FROM {t} WHERE {tc} > ? ORDER BY {tc} DESC", (time.time() - 86400,)).fetchall():
        d = dict(zip(cols, r))
        bad = [k for k, v in d.items() if k not in (tc, "run_id") and isinstance(v, (int, float)) and v and any(w in k for w in ("error", "traceback", "died", "locked", "fail"))]
        if bad: print(time.strftime("%d %H:%M", time.localtime(d[tc] + 3600)), {k: d[k] for k in bad}, {k: d[k] for k in cols if k in ("stalls", "cycles")})
print("== blocked by owner-balance rule")
for r in db.execute("SELECT symbol, chain, fdv, liq, first_seen FROM shadow WHERE reason LIKE '%change holder balances%' ORDER BY first_seen DESC LIMIT 15").fetchall():
    print(r[0], r[1], "mcap", r[2], "liq", r[3], time.strftime("%d %H:%M", time.localtime(r[4] + 3600)))
