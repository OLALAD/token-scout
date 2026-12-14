"""wartimewhy.py (read-only): what did the scanner/radar do with the real WARTIME pool?"""
import sqlite3, time, requests
P = "0x7C88c57Ba1b86f2b90818C5c9d0946187bA691F9".lower()
db = sqlite3.connect("tokens.db"); T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
for tb, c in (("candidates", "first_seen,fdv0,liq0,age_h,h1,reason"), ("shadow", "first_seen,fdv,liq,score,risk,reason"), ("watch_alerts", "sent_at,fdv,reason"), ("momentum_alerts", "sent_at,fdv"), ("momentum_log", "ts,fdv,liquidity,score,risk")):
    try:
        rows = db.execute(f"select {c} from {tb} where chain='eth' and lower(pool)=? order by 1", (P,)).fetchall()
        print(tb, len(rows), [[T(r[0])] + list(r[1:]) for r in rows[:6]])
    except Exception as e: print(tb, "n/a", str(e)[:50])
rs = db.execute("select ts,age_h,fdv,liq,h1,buyers,buys,sells,price from eth_radar where lower(pool)=? order by ts", (P,)).fetchall()
print("radar snapshots:", len(rs))
for r in rs[:3] + rs[-6:]: print("  ", T(r[0]), f"age {r[1]:.1f}h mcap ${r[2]/1e3:,.0f}k liq ${r[3]/1e3:,.0f}k 1h {r[4]:+.0f}% buyers {r[5]} buys/sells {r[6]}/{r[7]}")
# is it on GeckoTerminal trending / new lists right now?
H = {"Accept": "application/json;version=20230302"}
for dur in ("1h", "6h"):
    for pg in (1, 2, 3):
        try:
            ds = requests.get("https://api.geckoterminal.com/api/v2/networks/eth/trending_pools", params={"duration": dur, "page": pg}, headers=H, timeout=25).json().get("data", [])
        except Exception: ds = []
        hit = [i + 1 for i, x in enumerate(ds) if x["attributes"]["address"].lower() == P]
        print(f"trending {dur} p{pg}: {len(ds)} pools, WARTIME {hit or 'absent'}"); time.sleep(3)
