"""whyeth.py (read-only): candidate record for NIO and MIAOMIAO on eth."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
for sym in ("NIO", "MIAOMIAO"):
    for r in db.execute("SELECT chain,pool,first_seen,reason,price0,fdv0,liq0,age_h,h1,h6,h24,vol1,buyers1,trades1 FROM candidates WHERE symbol=? ORDER BY first_seen", (sym,)):
        print(sym, r[0], r[1][:10], T(r[2]), "reason:", r[3], "| fdv", r[5], "liq", r[6], "age", r[7], "h1", r[8], "h6", r[9], "h24", r[10], "vol1", r[11], "buyers", r[12], "trades", r[13])
    for r in db.execute("SELECT chain,symbol,reason,first_seen,fdv,liq,risk FROM shadow WHERE symbol=?", (sym,)):
        print("  shadow:", r)
