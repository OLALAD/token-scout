import sqlite3, time
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
P = "0x4e87eac9fe8f2ae6867b7d9713d29161f2df94c50cf80896b59e95679b517289"
for r in db.execute("select ts,age_h,fdv,liq,h1,h6,buys,sells,buyers,vol1 from eth_radar where pool=? order by ts desc limit 8", (P,)): print(T(r[0]), f"age {r[1]:.1f}h mcap ${r[2]/1e3:,.0f}k liq ${r[3]/1e3:,.0f}k 1h {r[4]:+.0f}% buyers {r[8]} buys/sells {r[6]}/{r[7]}")
print("radar pools in last 30 min meeting feed rule (liq>=30k, buyers>=50, 1h>=10):")
for r in db.execute("select symbol,max(ts),liq,buyers,h1 from eth_radar where ts>? group by pool", (time.time()-1800,)): 
    if r[2] >= 30000 and r[3] >= 50 and r[4] >= 10: print("  ", r[0], r[2], r[3], r[4])
