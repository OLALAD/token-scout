import sqlite3, time
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
try:
    print("tracked_log rows:", db.execute("select count(*) from tracked_log").fetchone()[0])
    for r in db.execute("select ts,price,mcap,liq,buys1h,sells1h,vol1h,vol24h,h1 from tracked_log order by ts desc limit 5"): print("  ", T(r[0]), f"price {r[1]:.3e} mcap ${r[2]:,.0f} liq ${r[3]:,.0f} buys/sells {r[4]}/{r[5]} vol1h ${r[6]:,.0f} vol24h ${r[7]:,.0f} 1h {r[8]}%")
    print("messages:", list(db.execute("select kind, ts from tracked_msgs")))
except Exception as e: print("no tracked data yet:", e)
