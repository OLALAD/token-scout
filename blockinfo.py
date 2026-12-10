"""blockinfo.py (read-only): when and why were TWO, VEPE, UEI, REVBTC and Cupsey blocked, and at what market cap."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600))
for sym in ("TWO", "VEPE", "QEPE", "UEI", "REVBTC", "Cupsey"):
    print("==", sym)
    for r in db.execute("SELECT chain,pool,reason,first_seen,fdv,liq,score,risk,price_usd FROM shadow WHERE symbol=? ORDER BY first_seen", (sym,)):
        print(f"  skipped (shadow)  {T(r[3])} | {r[2]} | mcap ${(r[4] or 0):,.0f} | liq ${(r[5] or 0):,.0f} | score {r[6] or 0:.0f} risk {r[7] or 0:.0f} | {r[0]} {r[1][:8]}")
    for r in db.execute("SELECT chain,pool,reason,first_seen,age_h,fdv0,liq0,h1,h6,h24 FROM candidates WHERE symbol=? ORDER BY first_seen", (sym,)):
        print(f"  first seen        {T(r[3])} | {r[2]} | mcap ${(r[5] or 0):,.0f} | liq ${(r[6] or 0):,.0f} | age {r[4] if r[4] is None else round(r[4],1)}h | 1h {r[7]:+.0f}% 6h {r[8]:+.0f}% 24h {r[9]:+.0f}% | {r[0]} {r[1][:8]}")
    try:
        for r in db.execute("SELECT chain,reason,sent_at,fdv FROM watch_alerts WHERE symbol=?", (sym,)):
            print(f"  WATCH SENT        {T(r[2])} | {r[1]} | mcap ${(r[3] or 0):,.0f} | {r[0]}")
    except Exception: pass
    for r in db.execute("SELECT chain,sent_at,fdv FROM momentum_alerts WHERE symbol=?", (sym,)):
        print(f"  ALERT SENT        {T(r[1])} | mcap ${(r[2] or 0):,.0f} | {r[0]}")
