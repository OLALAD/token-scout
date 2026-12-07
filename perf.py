import sqlite3, time
db = sqlite3.connect("tokens.db")
now = time.time()
start = float(open("page_start.txt").read().strip())
rows = db.execute("SELECT symbol, chain, pool, sent_at, score, risk, fdv, price_usd FROM momentum_alerts WHERE sent_at>=? ORDER BY sent_at", (start,)).fetchall()
print("NEW ALERTS SINCE THE PAGE WAS CLEARED:", len(rows))
for sym, ch, pool, t, score, risk, fdv, entry in rows:
    pr = [r for r in db.execute("SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t)) if r[1]]
    c = db.execute("SELECT age_h, h1, h6, h24, buyers1 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    w = [(r[0], time.strftime('%H:%M', time.gmtime(r[1]))) for r in db.execute("SELECT kind, sent_at FROM exit_warnings WHERE chain=? AND pool=?", (ch, pool))]
    pf = [r[0] for r in db.execute("SELECT kind FROM profit_alerts WHERE chain=? AND pool=?", (ch, pool))]
    if not pr or not entry:
        print(f"{sym} {ch} {time.strftime('%H:%M', time.gmtime(t))}UTC no price records yet"); continue
    peak = max(p[1] for p in pr) / entry; last = pr[-1][1] / entry
    liq0 = pr[0][3] or 0; liqn = pr[-1][3] or 0
    tpk = [p[0] for p in pr if p[1] == max(x[1] for x in pr)][0]
    print(f"{sym:9} {ch:6} alerted {time.strftime('%H:%M', time.gmtime(t))}UTC ({(now-t)/3600:.1f}h ago) score {score:.0f} risk {risk:.0f} mcap {fdv:,.0f} | age/h1/h6/h24/buyers {c}")
    print(f"          peak {peak:.2f}x at +{(tpk-t)/60:.0f} min | now {last:.2f}x | liquidity {liq0:,.0f} -> {liqn:,.0f} | profit alerts {pf} | warnings {w}")
