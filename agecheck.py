"""agecheck.py (read-only): how did past alerts and watches do by coin age at the time they were sent? Paper rule: sell at 1.5x, stop at -30%, else last."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
def sim(prices, p0):
    ps = [(t, p, l or 0) for t, p, l in prices if p]
    if not ps: return None
    out = None
    for t, p, l in ps:
        if l < 3000: out = 0.0 if p / p0 < 0.7 else out; continue
        if p >= 1.5 * p0: out = 1.5; break
        if p <= 0.7 * p0: out = 0.7; break
    if out is None: out = min(ps[-1][1] / p0, 1.5)
    peak = max((p for t, p, l in ps if l >= 3000), default=p0) / p0
    return out, peak, ps[-1][2] < 1000
def rows(kind):
    if kind == "alert":
        q = "select a.chain,a.pool,a.symbol,a.sent_at,a.price_usd,c.age_h,c.first_seen from momentum_alerts a left join candidates c on c.chain=a.chain and c.pool=a.pool where a.price_usd>0 and a.sent_at<?"
    else:
        q = "select a.chain,a.pool,a.symbol,a.sent_at,a.price_usd,c.age_h,c.first_seen from watch_alerts a left join candidates c on c.chain=a.chain and c.pool=a.pool where a.price_usd>0 and a.sent_at<?"
    return db.execute(q, (now - 3 * 3600,)).fetchall()
for kind in ("alert", "watch"):
    res = {}
    for ch, pool, sym, sent, p0, age0, fs in rows(kind):
        if age0 is None or fs is None: continue
        age = age0 + max(0, (sent - fs)) / 3600
        tb = "shadow_prices" if kind == "watch" else "alert_prices"
        pr = db.execute(f"select ts,{'price_usd' if tb=='alert_prices' else 'price_usd'},{'liquidity'} from {tb} where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall()
        r = sim([(a, b, c) for a, b, c in pr], p0)
        if not r: continue
        key = (ch, "under 6h" if age < 6 else "6h+")
        res.setdefault(key, []).append((r, sym, age))
    print(f"== {kind}s (age when sent)")
    for key in sorted(res):
        v = res[key]; n = len(v)
        print(f"  {key[0]:6} {key[1]:9} n={n:3d} | paper avg {sum(x[0][0] for x in v)/n:.2f}x | reached 1.5x {sum(x[0][1]>=1.5 for x in v)} ({100*sum(x[0][1]>=1.5 for x in v)//n}%) | dead {sum(x[0][2] for x in v)} ({100*sum(x[0][2] for x in v)//n}%)")
