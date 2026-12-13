import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
P = "0xe543f9607b1574690f7d31bbd0b7edee6504148ffe8b4b9a4a8127b3ace6c619"
for tb, c in (("candidates", "first_seen,fdv0,liq0,age_h,h1,reason"), ("shadow", "first_seen,fdv,liq,score,risk,reason"), ("momentum_log", "ts,fdv,liquidity,score,risk"), ("watch_alerts", "sent_at,fdv,reason"), ("momentum_alerts", "sent_at,fdv")):
    try:
        for r in db.execute(f"select {c} from {tb} where chain='eth' and pool=? order by 1 limit 12", (P,)): print(tb, [T(r[0])] + list(r[1:]))
    except Exception as e: print(tb, "n/a", str(e)[:50])
