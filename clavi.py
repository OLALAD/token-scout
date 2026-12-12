"""clavi.py (read-only): every record of coins named CLAVICUL*: pools, mints, block reasons, alert."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
for tb, cols in (("candidates", "chain,pool,symbol,first_seen,fdv0,reason"), ("momentum_alerts", "chain,pool,token,symbol,sent_at,fdv"), ("shadow", "*"), ("watch_alerts", "chain,pool,symbol,sent_at"), ("repeat_block", "*"), ("momentum_log", "*")):
    try:
        cur = db.execute(f"select {cols} from {tb} where upper(symbol) like 'CLAVICUL%' limit 12")
        print("==", tb, [d[0] for d in cur.description])
        for r in cur.fetchall(): print("  ", [(T(x) if isinstance(x, float) and x > 1.7e9 else x) for x in r])
    except Exception as e: print("==", tb, "n/a", str(e)[:60])
print("== shadow reasons for those pools")
for r in db.execute("select s.* from shadow s where upper(s.symbol) like 'CLAVICUL%' order by 1 limit 12"): print("  ", r)
