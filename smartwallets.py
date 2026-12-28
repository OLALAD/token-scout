"""smartwallets.py (read-only): proxy smart-money study from data we already have. Wallets that were top-10 holders (at alert/watch time) in several different Solana coins:
do the coins they sit in do better than coins without them? Top holders at alert time are NOT the same as early buyers; this is a first look only."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
def sim(prices, p0):
    ps = [(t, p, l or 0) for t, p, l in prices if p]
    if not ps: return None
    for t, p, l in ps:
        if l < 3000: return 0.7 if p / p0 < 0.7 else min(p / p0, 1.5)
        if p >= 1.5 * p0: return 1.5
        if p <= 0.7 * p0: return 0.7
    return min(ps[-1][1] / p0, 1.5)
outcome = {}
for tb, pt in (("momentum_alerts", "alert_prices"), ("watch_alerts", "shadow_prices")):
    for ch, pool, sent, p0 in db.execute(f"select chain,pool,sent_at,price_usd from {tb} where chain='solana' and price_usd>0 and sent_at<?", (now - 6 * 3600,)):
        r = sim(db.execute(f"select ts,price_usd,liquidity from {pt} where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall(), p0)
        if r is not None: outcome.setdefault(pool, r)
coin_w = {}
for pool, in db.execute("select distinct pool from ww_snap where chain='solana' and kind='top'").fetchall():
    ts0 = db.execute("select min(ts) from ww_snap where chain='solana' and pool=? and kind='top'", (pool,)).fetchone()[0]
    coin_w[pool] = {w for w, in db.execute("select wallet from ww_snap where chain='solana' and pool=? and kind='top' and ts=?", (pool, ts0))}
coins = {p: ws for p, ws in coin_w.items() if p in outcome}
print("solana coins with holder snapshot and outcome:", len(coins), "| avg paper all:", f"{sum(outcome[p] for p in coins)/max(len(coins),1):.2f}x")
cnt = {}
for p, ws in coins.items():
    for w in ws: cnt.setdefault(w, []).append(p)
rep = {w: ps for w, ps in cnt.items() if len(ps) >= 3}
print("wallets in the top 10 of 3+ different coins:", len(rep))
for w, ps in sorted(rep.items(), key=lambda x: -len(x[1]))[:12]:
    print(f"  {w[:6]}..{w[-4:]}  in {len(ps)} coins | avg paper {sum(outcome[p] for p in ps)/len(ps):.2f}x | wins {sum(outcome[p] >= 1.5 for p in ps)}")
withr = [p for p, ws in coins.items() if ws & set(rep)]; without = [p for p in coins if p not in withr]
for name, g in (("coins WITH a repeat wallet", withr), ("coins WITHOUT", without)):
    if g: print(f"  {name:28} n={len(g):3d} | avg paper {sum(outcome[p] for p in g)/len(g):.2f}x | reached 1.5x {100*sum(outcome[p] >= 1.5 for p in g)//len(g)}%")
