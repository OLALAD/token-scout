import sqlite3, time
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600)) + " Lagos"
for r in db.execute("select chain,pool,symbol,reason,first_seen,fdv,liq,score,risk from shadow where upper(symbol)='AINN'"): print("SHADOW (blocked/not sent):", r[0], r[1][:10], "reason:", r[3], "at", T(r[4]), f"mcap ${r[5]:,.0f} liq ${r[6]:,.0f} score {r[7]} risk {r[8]}")
for r in db.execute("select * from candidates where upper(symbol)='AINN'"): print("CANDIDATE row:", r)
cols = [c[1] for c in db.execute("pragma table_info(momentum_log)")]; print("momentum_log cols:", cols)
for r in db.execute("select * from momentum_log where upper(symbol)='AINN' order by ts"): print("MOMENTUM_LOG:", r)
for t in ("rejections", "reject_log", "health_log"):
    try: print(t, db.execute(f"select count(*) from {t}").fetchone())
    except Exception: pass
