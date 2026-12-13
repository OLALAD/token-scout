"""blocktest.py (read-only): outcome of coins blocked by a rule (from shadow + shadow_prices): how many ran, how many died."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
for reason in ("repeat wallets", "liquidity not locked", "liquidity above market cap", "creator rugged before", "bot-like buying", "copied name", "weak momentum"):
    rows = db.execute("select chain,pool,symbol,first_seen,price_usd,fdv from shadow where reason=? and price_usd>0", (reason,)).fetchall()
    res = []
    for ch, pool, sym, t0, p0, fdv in rows:
        ps = db.execute("select price_usd,liquidity from shadow_prices where chain=? and pool=? and ts>? and price_usd>0 order by ts", (ch, pool, t0)).fetchall()
        if len(ps) < 2: continue
        best = max([p for p, l in ps if (l or 0) >= 3000] or [0]) / p0
        last, liq = ps[-1][0] / p0, ps[-1][1] or 0
        res.append((best, last, liq, sym, fdv))
    if not res: print(f"{reason}: no priced coins"); continue
    n = len(res); r15 = sum(1 for r in res if r[0] >= 1.5); r2 = sum(1 for r in res if r[0] >= 2)
    dead = sum(1 for r in res if r[1] <= 0.3 or r[2] < 1000); alive_up = sum(1 for r in res if r[1] >= 1.0 and r[2] >= 5000)
    print(f"{reason}: {n} coins | reached 1.5x: {r15} ({r15*100//n}%) | 2x: {r2} | dead/down 70%+: {dead} ({dead*100//n}%) | still above entry with liquidity: {alive_up}")
    for b, l, lq, s, f in sorted(res, reverse=True)[:4]: print(f"     best {b:.2f}x last {l:.2f}x liq ${lq/1e3:,.0f}k  {s[:12]} mcap ${f/1e3:,.0f}k")
