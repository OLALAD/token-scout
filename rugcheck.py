"""Compare every alert: size, liquidity, risk, and what happened to liquidity afterwards."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
rows = db.execute("SELECT symbol, chain, pool, sent_at, score, risk, fdv, price_usd FROM momentum_alerts ORDER BY sent_at").fetchall()
print("sym chain | mcap | liq0 | liq/mcap | score risk | liq min%  last price% | rug?")
for sym, ch, pool, t0, score, risk, fdv, entry in rows:
    pr = db.execute("SELECT price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)).fetchall()
    pr = [p for p in pr if p[0] and p[1]]
    if len(pr) < 3 or not entry:
        print(sym, ch, "not enough data"); continue
    liq0 = pr[0][1]; lmin = min(p[1] for p in pr); last = pr[-1][0]
    drop = (lmin / liq0 - 1) * 100; chg = (last / entry - 1) * 100
    rug = "RUG" if drop <= -50 or chg <= -80 else ""
    print(f"{sym[:10]:10} {ch[:6]:6} | {fdv or 0:>9.0f} | {liq0:>7.0f} | {liq0/(fdv or 1):.2f} | {score:.0f} {risk:.0f} | {drop:+.0f}%  {chg:+.0f}% | {rug}")
