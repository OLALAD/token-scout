"""satcompare.py: SATINU next to every other alert, on everything we recorded. Is there anything only SATINU had?"""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
rows = []
for ch, pool, sym, tok, sent, risk, score, p0, fdv in db.execute("SELECT chain,pool,symbol,token,sent_at,risk,score,price_usd,fdv FROM momentum_alerts WHERE price_usd>0 AND fdv>0 AND sent_at>? ORDER BY sent_at", (time.time()-5*86400,)):
    c = db.execute("SELECT first_seen, age_h, h1, h6, h24, vol1, buyers1, trades1, fdv0, liq0 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    cc = db.execute("SELECT wallet_age_h, holds_pct, creates, risk_add FROM creator_checks WHERE chain=? AND pool=?", (ch, pool)).fetchone() if True else None
    hs = db.execute("SELECT holders, top1, top5, top10 FROM holder_stats WHERE mint=? ORDER BY ts LIMIT 1", (tok,)).fetchone()
    ap = db.execute("SELECT liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? AND liquidity>0 ORDER BY ts LIMIT 1", (ch, pool, sent)).fetchone()
    d = dict(sym=sym, risk=risk, score=score, mcap=fdv, liq=ap[0] if ap else None)
    if c:
        d.update(age=c[1] + (sent - c[0]) / 3600 if c[1] is not None else None, h1=c[2], h6=c[3], h24=c[4],
                 vol_mc=(c[5] / c[8]) if c[5] and c[8] else None, buyers=c[6], trades=c[7])
    if cc: d.update(dev_age=cc[0], dev_holds=cc[1], dev_creates=cc[2])
    if hs: d.update(holders=hs[0], top1=hs[1], top10=hs[3])
    rows.append(d)
sat = next(r for r in rows if r["sym"] == "SATINU")
others = [r for r in rows if r["sym"] != "SATINU"]
print("feature        SATINU     others: min   median   max    SATINU rank (1 = highest of %d)" % len(rows))
for k in ("score","mcap","liq","age","h1","h6","h24","vol_mc","buyers","trades","dev_age","dev_holds","dev_creates","holders","top1","top10"):
    v = [r[k] for r in others if r.get(k) is not None]
    s = sat.get(k)
    if s is None or len(v) < 3:
        print(f"{k:12} {'n/a' if s is None else s:>10}   (others: {len(v)} with data)"); continue
    rank = 1 + sum(1 for x in v if x > s)
    fmt = (lambda x: f"{x:,.2f}") if max(abs(x) for x in v + [s]) < 1000 else (lambda x: f"{x:,.0f}")
    print(f"{k:12} {fmt(s):>10}   {fmt(min(v)):>10} {fmt(st.median(v)):>8} {fmt(max(v)):>10}   {rank}")
