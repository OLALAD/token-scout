"""What did rugged alerts look like at alert time, versus the others?"""
import sqlite3
db = sqlite3.connect("tokens.db")
rows = db.execute("""SELECT a.symbol, a.chain, a.pool, a.sent_at, a.score, a.risk, a.fdv, a.price_usd,
   c.age_h, c.h1, c.h6, c.h24, c.vol1, c.buyers1, c.trades1, c.liq0
   FROM momentum_alerts a LEFT JOIN candidates c ON c.chain=a.chain AND c.pool=a.pool ORDER BY a.sent_at""").fetchall()
print("sym | outcome | age_h | h1 h6 h24 | vol1 | buyers trades | liq/vol1 | mcap")
for sym, ch, pool, t0, score, risk, fdv, entry, age, h1, h6, h24, vol1, buyers, trades, liq0 in rows:
    pr = [r for r in db.execute("SELECT price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)) if r[0] and r[1]]
    if len(pr) < 3 or not entry:
        continue
    dl = (min(p[1] for p in pr) / pr[0][1] - 1) * 100
    chg = (pr[-1][0] / entry - 1) * 100
    tag = "RUG " if dl <= -50 or chg <= -80 else "ok  "
    f = lambda x: "?" if x is None else f"{x:.0f}"
    lv = f"{(liq0 or pr[0][1]) / vol1:.1f}" if vol1 else "?"
    print(f"{sym[:8]:8} {tag} {chg:+4.0f}% | age {f(age)}h | {f(h1)} {f(h6)} {f(h24)} | vol1 {f(vol1)} | {f(buyers)} {f(trades)} | {lv} | {fdv or 0:.0f} | {ch}")
