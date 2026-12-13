import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
try:
    print("rows", db.execute("select count(*) from eth_radar").fetchone()[0], "pools", db.execute("select count(distinct pool) from eth_radar").fetchone()[0])
    for ts, n in db.execute("select cast(ts/600 as int)*600, count(*) from eth_radar group by 1 order by 1 desc limit 8"): print(" ", T(ts), n, "rows")
    for r in db.execute("select symbol,age_h,fdv,liq,buyers from eth_radar order by ts desc limit 6"): print("  ", r[0][:16], f"age {r[1]:.1f}h mcap ${r[2]/1e3:,.0f}k liq ${r[3]/1e3:,.0f}k buyers {r[4]}")
except Exception as e: print("no table", e)
