import sqlite3, time, calendar
db = sqlite3.connect("tokens.db")
t0 = calendar.timegm((2026, 12, 6, 15, 38, 0))   # early discovery went live
rows = db.execute("SELECT symbol, chain, pool, sent_at, score, risk, fdv, price_usd FROM momentum_alerts WHERE sent_at>=? ORDER BY sent_at", (t0,)).fetchall()
print("alerts since early discovery:", len(rows))
for sym, ch, pool, t, score, risk, fdv, px in rows:
    pr = [r for r in db.execute("SELECT price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t)) if r[0]]
    c = db.execute("SELECT age_h, h1, h6, h24, buyers1 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    now = (pr[-1][0] / px - 1) * 100 if pr and px else 0
    peak = (max(p[0] for p in pr) / px - 1) * 100 if pr and px else 0
    print(f"{sym[:10]:10} {ch:6} {time.strftime('%H:%M', time.gmtime(t))}UTC score {score:.0f} risk {risk:.0f} mcap {fdv:.0f} | age/h1/h6/h24 {c} | peak {peak:+.0f}% now {now:+.0f}% records {len(pr)}")
print("\nskipped since early discovery, by reason:")
for r in db.execute("SELECT reason, count(*) FROM shadow WHERE first_seen>=? GROUP BY reason ORDER BY 2 DESC", (t0,)): print(" ", r)
print("candidates that passed filters since:", db.execute("SELECT count(*) FROM candidates WHERE first_seen>=? AND reason IN ('passed','lowcap rules')", (t0,)).fetchone()[0])

print("\nthe skipped coins in detail:")
for ch, pool, sym, reason, ts, p0, fdv, liq, score, risk in db.execute("SELECT chain, pool, symbol, reason, first_seen, price_usd, fdv, liq, score, risk FROM shadow WHERE first_seen>=? ORDER BY first_seen", (t0,)):
    px = [r[0] for r in db.execute("SELECT price_usd FROM shadow_prices WHERE chain=? AND pool=? AND ts>? ORDER BY ts", (ch, pool, ts)) if r[0]]
    c = db.execute("SELECT age_h, h1, h6 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    pk = max(px) / p0 if px and p0 else 0; nw = px[-1] / p0 if px and p0 else 0
    print(f"{time.strftime('%H:%M', time.gmtime(ts))} {sym[:10]:10} {reason[:26]:26} mcap {fdv or 0:>8.0f} liq {liq or 0:>7.0f} score {score or 0:.0f} risk {risk or 0:.0f} age/h1/h6 {c} peak {pk:.2f}x now {nw:.2f}x ({len(px)} recs)")
print("\nrejection reasons of ALL candidates since (including early filters):")
for r in db.execute("SELECT reason, count(*) FROM candidates WHERE first_seen>=? GROUP BY reason ORDER BY 2 DESC", (t0,)): print(" ", r)
