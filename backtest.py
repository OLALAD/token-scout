"""backtest.py (read-only): which signals go with winners? All alerts + watches ever sent, settled 6h+. Paper rule: sell at 1.5x, stop -30%, rug counts as loss.
Prints average paper result per bin with +/- (standard error). Differences smaller than that are noise."""
import sqlite3, time, math
db = sqlite3.connect("tokens.db"); now = time.time()
import cleanprices
def sim(rows, p0):
    ps = [(t, p, l or 0) for t, p, l in rows if p]
    if not ps: return None
    for t, p, l in ps:
        if l < 3000: return 0.7 if p / p0 < 0.7 else min(p / p0, 1.5)
        if p >= 1.5 * p0: return 1.5
        if p <= 0.7 * p0: return 0.7
    return min(ps[-1][1] / p0, 1.5)
data = []
for kind, tb, pt, q in (("alert", "momentum_alerts", "alert_prices", "select chain,pool,sent_at,price_usd,fdv,score,risk from momentum_alerts where price_usd>0 and sent_at<?"),
                        ("watch", "watch_alerts", "shadow_prices", "select w.chain,w.pool,w.sent_at,w.price_usd,w.fdv,s.score,s.risk from watch_alerts w left join shadow s on s.chain=w.chain and s.pool=w.pool where w.price_usd>0 and w.sent_at<?")):
    for ch, pool, sent, p0, fdv, score, risk in db.execute(q, (now - 6 * 3600,)):
        pr = db.execute(f"select ts,price_usd,liquidity from {pt} where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall()
        if len(pr) < 3: continue
        out = sim(pr, p0)
        if out is None: continue
        liq = next((l for t, p, l in pr if l), None)
        c = db.execute("select age_h,first_seen from candidates where chain=? and pool=?", (ch, pool)).fetchone()
        age = (c[0] + max(0, sent - c[1]) / 3600) if c and c[0] is not None and c[1] else None
        hr = (time.gmtime(sent + 3600).tm_hour)
        data.append(dict(kind=kind, ch=ch, out=out, fdv=fdv or 0, ratio=(liq / fdv) if liq and fdv else None, score=score, risk=risk, age=age, hr=hr))
def stat(g):
    n = len(g); xs = [x["out"] for x in g]; m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / max(n - 1, 1)); return n, m, sd / math.sqrt(n), 100 * sum(x >= 1.5 for x in xs) // n
def show(title, key, bins):
    print(f"\n-- {title}")
    for name, f in bins:
        g = [x for x in data if f(x[key]) if x[key] is not None]
        if len(g) < 5: print(f"  {name:22} n={len(g)} (too few)"); continue
        n, m, se, w = stat(g); print(f"  {name:22} n={n:3d} | paper {m:.2f}x +/-{se:.2f} | hit 1.5x {w}%" + ("  (thin)" if n < 15 else ""))
n, m, se, w = stat(data); print(f"ALL sent coins settled: n={n} paper {m:.2f}x +/-{se:.2f} | hit 1.5x {w}%")
for k in ("alert", "watch"):
    g = [x for x in data if x["kind"] == k]; n, m, se, w = stat(g); print(f"  {k}: n={n} paper {m:.2f}x +/-{se:.2f}")
for c in ("solana", "eth", "bsc"):
    g = [x for x in data if x["ch"] == c]
    if len(g) >= 5: n, m, se, w = stat(g); print(f"  {c}: n={n} paper {m:.2f}x +/-{se:.2f}")
show("market cap at send", "fdv", [("<$100k", lambda v: v < 1e5), ("$100k-250k", lambda v: 1e5 <= v < 2.5e5), ("$250k-1M", lambda v: 2.5e5 <= v < 1e6), ("$1M-5M", lambda v: 1e6 <= v < 5e6), (">$5M", lambda v: v >= 5e6)])
show("liquidity / market cap", "ratio", [("<5%", lambda v: v < .05), ("5-10%", lambda v: .05 <= v < .10), ("10-20%", lambda v: .10 <= v < .20), (">=20%", lambda v: v >= .20)])
show("score", "score", [("<65", lambda v: v < 65), ("65-75", lambda v: 65 <= v < 75), ("75-85", lambda v: 75 <= v < 85), (">=85", lambda v: v >= 85)])
show("risk", "risk", [("<=30", lambda v: v <= 30), ("31-45", lambda v: 30 < v <= 45), ("46-60", lambda v: 45 < v <= 60), (">60", lambda v: v > 60)])
show("coin age at send", "age", [("<6h", lambda v: v < 6), ("6-12h", lambda v: 6 <= v < 12), ("12-48h", lambda v: 12 <= v < 48), (">48h", lambda v: v >= 48)])
show("hour sent (Lagos)", "hr", [("00-06", lambda v: v < 6), ("06-12", lambda v: 6 <= v < 12), ("12-18", lambda v: 12 <= v < 18), ("18-24", lambda v: v >= 18)])
print("\n=== SOLANA ONLY ===")
sol = [x for x in data if x["ch"] == "solana"]
def sbin(title, key, bins):
    print(f"-- {title}")
    for name, f in bins:
        g = [x for x in sol if x[key] is not None and f(x[key])]
        if len(g) < 5: print(f"  {name:22} n={len(g)} (too few)"); continue
        n, m, se, w = stat(g); print(f"  {name:22} n={n:3d} | paper {m:.2f}x +/-{se:.2f} | hit 1.5x {w}%" + ("  (thin)" if n < 15 else ""))
sbin("market cap", "fdv", [("<$100k", lambda v: v < 1e5), ("$100k-250k", lambda v: 1e5 <= v < 2.5e5), ("$250k-1M", lambda v: 2.5e5 <= v < 1e6), (">$1M", lambda v: v >= 1e6)])
sbin("score", "score", [("<85", lambda v: v < 85), (">=85", lambda v: v >= 85)])
sbin("age", "age", [("<6h", lambda v: v < 6), ("6h+", lambda v: v >= 6)])
