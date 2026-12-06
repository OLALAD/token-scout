import sqlite3, time
db = sqlite3.connect("tokens.db")
for sym, ch, pool, t, score, risk, fdv, px in db.execute("SELECT symbol, chain, pool, sent_at, score, risk, fdv, price_usd FROM momentum_alerts ORDER BY sent_at DESC LIMIT 3"):
    print(f"{sym} {ch} alerted {time.strftime('%H:%M UTC', time.gmtime(t))} ({(time.time()-t)/60:.0f} min ago) score {score:.0f} risk {risk:.0f} mcap {fdv:.0f}")
    print("  pool", pool)
    for ts, p, f, l in db.execute("SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t)):
        print(f"  {time.strftime('%H:%M', time.gmtime(ts))} {(p/px-1)*100 if px and p else 0:+.0f}% mcap {f or 0:.0f} liq {l or 0:.0f}")
    for r in db.execute("SELECT kind, sent_at FROM exit_warnings WHERE chain=? AND pool=?", (ch, pool)): print("  warning", r[0], time.strftime('%H:%M', time.gmtime(r[1])))
    for r in db.execute("SELECT * FROM holder_stats ORDER BY ts DESC LIMIT 0"): pass
