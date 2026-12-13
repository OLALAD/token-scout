"""reviewx.py (read-only): Sunday review extras: run_health errors in 24h, FINE history, health warnings sent."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
print("run_health rows with problems (24h): ts, stalls, tracebacks, locked, cycles, alerts, scout_died")
for r in db.execute("select ts,stalls,tracebacks,locked,cycles,alerts,scout_died from run_health where ts>? and (tracebacks>0 or cycles=0 or scout_died>0) order by ts", (now - 86400,)): print("  ", T(r[0]), r[1:])
print("health warnings sent (24h):", [T(r[0]) for r in db.execute("select ts from health_sent where ts>?", (now - 86400,))])
print("\nFINE alerts:")
for ch, pool, sent, p0, fdv in db.execute("select chain,pool,sent_at,price_usd,fdv from momentum_alerts where upper(symbol)='FINE' order by sent_at"):
    ps = [(t, p, l) for t, p, l in db.execute("select ts,price_usd,liquidity from alert_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)) if p]
    print(f" alert {T(sent)} mcap ${fdv/1e3:,.0f}k price {p0:.3e}")
    for t, p, l in ps[:: max(1, len(ps) // 12)]: print(f"    {T(t)} {p/p0:5.2f}x liq ${(l or 0)/1e3:,.0f}k")
    if ps: print(f"    last {T(ps[-1][0])} {ps[-1][1]/p0:.2f}x liq ${(ps[-1][2] or 0)/1e3:,.0f}k")
    for tb in ("exit_warnings", "profit_alerts"):
        try:
            for r in db.execute(f"select * from {tb} where chain=? and pool=?", (ch, pool)): print("   ", tb, [T(x) if isinstance(x, float) and x > 1.7e9 else x for x in r[2:]])
        except Exception: pass
