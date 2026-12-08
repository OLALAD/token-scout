"""alertfeat.py: facts about every alert at the time it was sent, next to how it ended. Looking for what the losers share."""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = []
for ch, pool, sym, tok, sent, score, risk, p0, fdv in db.execute("SELECT chain,pool,symbol,token,sent_at,score,risk,price_usd,fdv FROM momentum_alerts WHERE price_usd>0 AND fdv>0 AND sent_at>? ORDER BY sent_at", (time.time()-5*86400,)):
    ap = db.execute("SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)).fetchall()
    if len(ap) < 3: continue
    liq0 = next((r[3] for r in ap if r[3]), None)
    def val(r): return 0.0 if (r[1] is None or r[1] <= 1e-12 or (r[3] is not None and r[3] < 100)) else r[1]/p0
    final = val(ap[-1]); peak = max(val(r) for r in ap)
    try:
        pk = db.execute("SELECT high FROM alert_peaks WHERE chain=? AND pool=?", (ch, pool)).fetchone()
        if pk and pk[0]: peak = max(peak, pk[0]/p0)
    except Exception: pass
    c = db.execute("SELECT first_seen, age_h, h1, h6, h24, vol1, buyers1, trades1 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    age = (c[1] + (sent - c[0])/3600) if c and c[1] is not None else None
    h = db.execute("SELECT top1, top10 FROM holder_stats WHERE mint=? ORDER BY ts LIMIT 1", (tok,)).fetchone()
    rows.append(dict(sym=sym, t=sent, risk=risk, score=score, mcap=fdv, liq=liq0, lm=(liq0/fdv if liq0 else None), age=age,
                     h1=c[2] if c else None, h24=c[4] if c else None, top1=h[0] if h else None, top10=h[1] if h else None, peak=peak, final=final, ch=ch))
print("sym        sent(local) risk score  mcap    liq/mcap age_h  h24%   top1  top10  | peak  final")
for r in rows:
    f = lambda x, fmt: (fmt % x) if x is not None else "  n/a"
    print(f"{r['sym'][:10]:10} {T(r['t'])}  {r['risk']:4.0f} {r['score']:4.0f} {r['mcap']/1000:6.0f}k {f(r['lm'],'%6.2f')} {f(r['age'],'%6.1f')} {f(r['h24'],'%6.0f')} {f(r['top1'],'%5.1f')} {f(r['top10'],'%5.1f')} | {r['peak']:4.2f}x {r['final']:4.2f}x")
def grp(title, key, buckets):
    print("\n" + title)
    for name, fn in buckets:
        v = [r for r in rows if r[key] is not None and fn(r[key])]
        if v: print(f"  {name:14} n={len(v):2}  median final {st.median(r['final'] for r in v):.2f}x  dead(<0.3x) {sum(r['final']<0.3 for r in v)}/{len(v)}  median peak {st.median(r['peak'] for r in v):.2f}x")
grp("by risk score", "risk", [("under 60", lambda x: x<60), ("exactly 60", lambda x: x>=60)])
grp("by market cap at alert", "mcap", [("under 200k", lambda x: x<2e5), ("200k-500k", lambda x: 2e5<=x<5e5), ("500k and up", lambda x: x>=5e5)])
grp("by liquidity / market cap", "lm", [("under 0.10", lambda x: x<0.10), ("0.10-0.20", lambda x: 0.10<=x<0.20), ("0.20 and up", lambda x: x>=0.20)])
grp("by age at alert (hours)", "age", [("under 2h", lambda x: x<2), ("2h-6h", lambda x: 2<=x<6), ("6h and up", lambda x: x>=6)])
grp("by 24h change at first sight", "h24", [("under 100%", lambda x: x<100), ("100-500%", lambda x: 100<=x<500), ("500% and up", lambda x: x>=500)])
