import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time(); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
print("watch alerts since 13:00 Lagos (all chains):")
for r in db.execute("select sent_at,chain,symbol,reason,fdv from watch_alerts where sent_at>? order by sent_at", (now - 5 * 3600,)): print("  ", T(r[0]), r[1], r[2], "|", r[3], f"| ${r[4]/1e3:,.0f}k")
print("radar find watches ever:", db.execute("select count(*) from watch_alerts where reason like '%radar find%'").fetchone()[0])
print("ETH radar pools seen last 60 min meeting feed rule:")
for r in db.execute("select symbol,max(ts),liq,buyers,h1,fdv,age_h from eth_radar where ts>? group by pool", (now - 3600,)):
    if r[2] >= 30000 and r[3] >= 50 and r[4] >= 10: print("  ", r[0], f"liq ${r[2]/1e3:,.0f}k buyers {r[3]} 1h {r[4]:+.0f}% mcap ${r[5]/1e3:,.0f}k age {r[6]:.1f}h")
print("radar rows last 60 min:", db.execute("select count(*), count(distinct pool) from eth_radar where ts>?", (now - 3600,)).fetchone())
