"""risktest.py (read-only): how did watch coins do by risk band? Paper rule: sell at 1.5x, stop at -30%, else last price."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
rows = db.execute("SELECT w.chain,w.pool,w.symbol,w.reason,w.sent_at,w.price_usd,s.risk,c.age_h,c.first_seen FROM watch_alerts w LEFT JOIN shadow s ON s.chain=w.chain AND s.pool=w.pool LEFT JOIN candidates c ON c.chain=w.chain AND c.pool=w.pool WHERE w.price_usd>0 AND w.sent_at<?", (now - 3 * 3600,)).fetchall()
def sim(ch, pool, sent, p0):
    ps = [(t, p, l or 0) for t, p, l in db.execute("SELECT ts, price_usd, liquidity FROM shadow_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)) if p]
    if not ps: return None
    best = max(p for _, p, l in ps if l >= 3000) / p0 if any(l >= 3000 for _, p, l in ps) else 0
    out = None
    for t, p, l in ps:
        if l < 3000: out = 0.0 if out is None and p / p0 < 0.7 else out; continue
        if p >= 1.5 * p0: out = 1.5; break
        if p <= 0.7 * p0: out = 0.7; break
    if out is None: out = min(ps[-1][1] / p0, 1.5)
    dead = ps[-1][2] < 1000
    return best, out, dead
bands = {"risk 61-70": lambda r: r is not None and 61 <= r <= 70, "risk 71-85": lambda r: r is not None and 71 <= r <= 85, "risk unknown/other": lambda r: r is None or r < 61 or r > 85}
for agefilter in ("all ages", "6h+ only"):
    print("=====", agefilter)
    for name, f in bands.items():
        for only in (False, True):
            res = []
            for ch, pool, sym, reason, sent, p0, risk, age0, fs in rows:
                if not f(risk): continue
                age = (age0 or 0) + max(0, (sent - (fs or sent))) / 3600
                if agefilter == "6h+ only" and age < 6: continue
                if only and any(k in (reason or "") for k in ("overextended", "too young", "creator risk", "no big run", "same name")): continue
                r = sim(ch, pool, sent, p0)
                if r: res.append(r)
            n = len(res)
            if n: print(f"{name:20} {'risk-only reasons' if only else 'all watch reasons':18} n={n:3d} | reached 1.5x {sum(b>=1.5 for b,_,_ in res):3d} ({100*sum(b>=1.5 for b,_,_ in res)//n}%) | paper avg {sum(o for _,o,_ in res)/n:.2f}x")
