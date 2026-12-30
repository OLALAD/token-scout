"""narrreport.py (read-only): do narrative/community signals go with winners? Paper rule sell 1.5x, stop -30%. +/- is the standard error; smaller gaps are noise."""
import sqlite3, time, math
db = sqlite3.connect("tokens.db"); now = time.time()
def sim(rows, p0):
    ps = [(t, p, l or 0) for t, p, l in rows if p]
    if not ps: return None
    for t, p, l in ps:
        if l < 3000: return 0.7 if p / p0 < 0.7 else min(p / p0, 1.5)
        if p >= 1.5 * p0: return 1.5
        if p <= 0.7 * p0: return 0.7
    return min(ps[-1][1] / p0, 1.5)
data = []
for kind, tb, pt in (("alert", "momentum_alerts", "alert_prices"), ("watch", "watch_alerts", "shadow_prices")):
    for ch, pool, sent, p0 in db.execute(f"select chain,pool,sent_at,price_usd from {tb} where price_usd>0 and sent_at<?", (now - 6 * 3600,)):
        n = db.execute("select twitter,telegram,website,desc_len,gt_score,theme,got_info from narr_log where chain=? and pool=?", (ch, pool)).fetchone()
        if not n or not n[6]: continue
        out = sim(db.execute(f"select ts,price_usd,liquidity from {pt} where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall(), p0)
        if out is not None: data.append(dict(ch=ch, out=out, tw=bool(n[0]), tg=bool(n[1]), web=bool(n[2]), desc=(n[3] or 0) > 20, gt=n[4], theme=n[5]))
tot = db.execute("select count(*), sum(got_info) from narr_log").fetchone()
print(f"logged coins: {tot[0]} | with GeckoTerminal info: {tot[1]} | with outcome and info: {len(data)}")
def stat(g):
    n = len(g); xs = [x["out"] for x in g]; m = sum(xs) / n; sd = math.sqrt(sum((x - m) ** 2 for x in xs) / max(n - 1, 1)); return n, m, sd / math.sqrt(n), 100 * sum(x >= 1.5 for x in xs) // n
def show(title, groups):
    print(f"\n-- {title}")
    for name, g in groups:
        if len(g) < 5: print(f"  {name:20} n={len(g)} (too few)"); continue
        n, m, se, w = stat(g); print(f"  {name:20} n={n:3d} | paper {m:.2f}x +/-{se:.2f} | hit 1.5x {w}%" + ("  (thin)" if n < 15 else ""))
if data:
    show("X handle listed", [("yes", [x for x in data if x["tw"]]), ("no", [x for x in data if not x["tw"]])])
    show("website listed", [("yes", [x for x in data if x["web"]]), ("no", [x for x in data if not x["web"]])])
    show("Telegram listed", [("yes", [x for x in data if x["tg"]]), ("no", [x for x in data if not x["tg"]])])
    show("description", [("yes", [x for x in data if x["desc"]]), ("no", [x for x in data if not x["desc"]])])
    show("any of X/website/Telegram", [("yes", [x for x in data if x["tw"] or x["web"] or x["tg"]]), ("none", [x for x in data if not (x["tw"] or x["web"] or x["tg"])])])
    show("GT score", [("<40", [x for x in data if x["gt"] is not None and x["gt"] < 40]), ("40-55", [x for x in data if x["gt"] is not None and 40 <= x["gt"] < 55]), (">=55", [x for x in data if x["gt"] is not None and x["gt"] >= 55])])
    show("theme", [(t, [x for x in data if x["theme"] == t]) for t in sorted({x["theme"] for x in data})])
    show("chain", [(c, [x for x in data if x["ch"] == c]) for c in ("solana", "eth", "bsc", "base")])
