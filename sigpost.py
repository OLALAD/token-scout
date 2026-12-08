"""sigpost.py: in the first 30 minutes after an alert, did liquidity or price behave differently for the coins that survived?"""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
rows = []
for ch, pool, sym, sent, p0 in db.execute("SELECT chain,pool,symbol,sent_at,price_usd FROM momentum_alerts WHERE price_usd>0 AND sent_at>? ORDER BY sent_at", (time.time()-5*86400,)):
    ap = db.execute("SELECT ts, price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)).fetchall()
    if len(ap) < 4: continue
    first = next((r for r in ap if r[2]), None)
    early = [r for r in ap if r[0] <= sent + 30*60 and r[2]]
    if not first or len(early) < 3: continue
    last_e = early[-1]
    liq_chg = last_e[2] / first[2] - 1
    px_e = last_e[1] / p0 - 1
    fin = ap[-1]
    final = 0.0 if (fin[1] is None or fin[1] <= 1e-12 or (fin[2] is not None and fin[2] < 100)) else fin[1] / p0
    rows.append((sym, liq_chg * 100, px_e * 100, final))
print("sym         liq change 30m   price change 30m   final x")
for s, l, p, f in rows: print(f"{s[:10]:10} {l:+10.0f}% {p:+14.0f}%   {f:6.2f}x")
def part(title, fn):
    a = [r for r in rows if fn(r)]; b = [r for r in rows if not fn(r)]
    for name, g in (("yes", a), ("no", b)):
        if g: print(f"  {title} {name:3}: n={len(g):2}  survived(>=0.3x) {sum(r[3]>=0.3 for r in g)}/{len(g)}  median final {st.median(r[3] for r in g):.2f}x")
print("\nliquidity up at least +5% after 30 min?"); part("liq up", lambda r: r[1] >= 5)
print("price up at least +10% after 30 min?"); part("price up", lambda r: r[2] >= 10)
print("liquidity down more than -15% after 30 min?"); part("liq down", lambda r: r[1] <= -15)
