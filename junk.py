import sqlite3, time
db = sqlite3.connect("tokens.db")
now = time.time()
rows = db.execute("SELECT chain, pool, symbol, reason, first_seen, price_usd, fdv, liq, score, risk FROM shadow WHERE first_seen>? ORDER BY first_seen", (now - 24*3600,)).fetchall()
print("skipped in the last 24h:", len(rows), "| distinct coins:", len({r[2].lower() for r in rows}))
by = {}
alive = dead = 0
for ch, pool, sym, reason, t0, p0, fdv, liq, score, risk in rows:
    recs = db.execute("SELECT price_usd, liquidity FROM shadow_prices WHERE chain=? AND pool=? AND ts>? ORDER BY ts", (ch, pool, t0)).fetchall()
    px = [p for p, _ in recs if p]
    last = px[-1] / p0 if px and p0 else None
    isdead = bool(recs) and (recs[-1][1] < 1000 or (last is not None and last <= 0.1))
    alive += (not isdead); dead += isdead
    d = by.setdefault(reason, [0, 0, 0, 0]); d[0] += 1; d[1] += isdead
    if px and p0 and max(px) / p0 >= 1.5 and not isdead: d[2] += 1
    if score and score >= 60: d[3] += 1
print("alive:", alive, "dead(rug/<$1k liq or -90%):", dead)
print("reason | total | dead | alive & ran 1.5x+ | had score>=60")
for k, v in sorted(by.items(), key=lambda x: -x[1][0]): print(f"  {k[:30]:30} {v[0]:3} {v[1]:3} {v[2]:3} {v[3]:3}")
print("alerts in last 24h:", db.execute("SELECT count(*) FROM momentum_alerts WHERE sent_at>?", (now-24*3600,)).fetchone()[0])
print("candidates seen last 24h by reason:")
for r in db.execute("SELECT reason, count(*) FROM candidates WHERE first_seen>? GROUP BY reason ORDER BY 2 DESC", (now-24*3600,)): print(" ", r)
