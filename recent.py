import sqlite3, time
db = sqlite3.connect("tokens.db")
print("RECENT ALERTS (last 12h), what WE recorded:")
for sym, ch, pool, tok, t, score, risk, fdv, px in db.execute("SELECT symbol, chain, pool, token, sent_at, score, risk, fdv, price_usd FROM momentum_alerts WHERE sent_at>? ORDER BY sent_at", (time.time()-12*3600,)):
    print(f"{sym} {ch} {time.strftime('%H:%M UTC', time.gmtime(t))} score {score:.0f} risk {risk:.0f} mcap {fdv:,.0f} price {px}")
    print("   token", tok, "| pool", pool)
    for ts, p, f, l in db.execute("SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts LIMIT 4", (ch, pool, t)):
        print(f"   {time.strftime('%H:%M', time.gmtime(ts))} price {p} mcap {f or 0:,.0f} liq {l or 0:,.0f}")
    for r in db.execute("SELECT kind, sent_at FROM exit_warnings WHERE chain=? AND pool=?", (ch, pool)): print("   warning", r[0])
