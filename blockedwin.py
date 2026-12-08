"""blockedwin.py (read-only): skipped coins that are doing well now (last >= 1.2x of price when skipped) or had a big peak."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = db.execute("SELECT chain,pool,symbol,reason,first_seen,price_usd,fdv,liq FROM shadow WHERE price_usd>0 ORDER BY first_seen").fetchall()
res = []
for ch, pool, sym, reason, t0, p0, fdv, liq in rows:
    ps = db.execute("SELECT ts,price_usd,liquidity FROM shadow_prices WHERE chain=? AND pool=? AND ts>=? AND price_usd>1e-12 ORDER BY ts", (ch, pool, t0)).fetchall()
    if not ps: continue
    res.append((sym, ch, reason, t0, fdv, liq, max(p[1] for p in ps)/p0, ps[-1][1]/p0, ps[-1][2], ps[-1][0]))
print("skipped coins with later prices:", len(res), "of", len(rows), "| oldest skip", T(rows[0][4]) if rows else "-")
print("== doing well now (last >= 1.2x), newest first")
w = [r for r in res if r[7] >= 1.2 and (r[8] or 0) >= 3000]
for sym, ch, reason, t0, fdv, liq, hi, last, lq, lts in sorted(w, key=lambda r: -r[3]):
    print(f"{sym[:10]:10} {ch:7} {reason[:22]:22} skipped {T(t0)} mcap {fdv/1000:5.0f}k | best {hi:5.2f}x now {last:5.2f}x liq {lq/1000:4.0f}k (checked {T(lts)})")
print("== not above 1.2x now but peaked >= 2x")
for sym, ch, reason, t0, fdv, liq, hi, last, lq, lts in sorted([r for r in res if r[6] >= 2 and r not in w], key=lambda r: -r[3]):
    print(f"{sym[:10]:10} {ch:7} {reason[:22]:22} skipped {T(t0)} | best {hi:5.2f}x now {last:5.2f}x")
print("== by reason: count / ended >=1x / dead(<0.3x)")
for reason in sorted(set(r[2] for r in res)):
    g = [r for r in res if r[2] == reason]
    print(f"{reason[:28]:28} {len(g):3d} {sum(1 for r in g if r[7]>=1):3d} {sum(1 for r in g if r[7]<0.3):3d}")
