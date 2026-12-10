"""profilestudy.py (read-only): backtest 'early runner' profiles on coins first seen in last 7 days."""
import sqlite3, time, statistics as st
db = sqlite3.connect("tokens.db"); now = time.time()
seen = set(); rows = []
for ch, pool, sym, t0, age, p0, fdv, liq, h1, h6, h24, vol1, b1, tr1 in db.execute(
        "SELECT chain,pool,symbol,first_seen,age_h,price0,fdv0,liq0,h1,h6,h24,vol1,buyers1,trades1 FROM candidates WHERE price0>1e-12 AND fdv0>5000 AND first_seen>? ORDER BY first_seen", (now-7*86400,)):
    if (ch, pool) in seen: continue
    seen.add((ch, pool))
    ps = [p[0] for p in db.execute("SELECT price_usd FROM candidate_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)) if p[0] and p[0] > 1e-12]
    if len(ps) < 3: continue
    mult = max(ps) / p0
    if mult > 200: continue
    rows.append(dict(sym=sym, ch=ch, age=age, fdv=fdv, lm=(liq/fdv if liq else 9), h1=h1 or 0, b1=b1 or 0, vf=(vol1/fdv if vol1 else 0),
                     mult=mult, last=ps[-1]/p0, run=(fdv*mult >= 1e6 and mult >= 2)))
n = len(rows); base = sum(r["run"] for r in rows) / n
print(f"{n} coins, {sum(r['run'] for r in rows)} runners, base {100*base:.1f}%  (~{n/7:.0f} coins/day seen)")
def test(name, f):
    g = [r for r in rows if r["age"] is not None and f(r)]
    if not g: print(f"\n{name}: no coins"); return
    k = sum(r["run"] for r in g)
    print(f"\n{name}\n  flagged {len(g)} ({len(g)/7:.1f}/day) | runners {k} ({100*k/len(g):.0f}%, lift {k/len(g)/base:.1f}x) | reached 1.5x {100*sum(r['mult']>=1.5 for r in g)//len(g)}% | reached 2x {100*sum(r['mult']>=2 for r in g)//len(g)}% | median best {st.median(r['mult'] for r in g):.2f}x | now below first price {100*sum(r['last']<1 for r in g)//len(g)}%")
    for r in g:
        if r["run"]: print(f"    runner: {r['sym'][:10]} {r['ch'][:3]} ${r['fdv']/1e3:.0f}k age {r['age']:.1f}h best {r['mult']:.1f}x")
test("A: age 2-24h, mcap 120k-1M, liq<30% mcap, 1h +50..200%, buyers 40-150", lambda r: 2<=r["age"]<24 and 120e3<=r["fdv"]<1e6 and r["lm"]<.3 and 50<=r["h1"]<200 and 40<=r["b1"]<150)
test("A2 looser: age 2-24h, mcap 100k-1M, liq<35%, 1h +40..250%, buyers 30-250", lambda r: 2<=r["age"]<24 and 100e3<=r["fdv"]<1e6 and r["lm"]<.35 and 40<=r["h1"]<250 and 30<=r["b1"]<250)
test("A3 minimal: age 2-24h, mcap 100k-1M, liq<35%, 1h +40..250%", lambda r: 2<=r["age"]<24 and 100e3<=r["fdv"]<1e6 and r["lm"]<.35 and 40<=r["h1"]<250)
test("B: Solana under 1h, mcap 600k-2M, 1h +100..250%", lambda r: r["ch"].startswith("sol") and r["age"]<1 and 600e3<=r["fdv"]<2e6 and 100<=r["h1"]<250)
test("B2: any chain under 1h, mcap 500k-3M, 1h +80..300%", lambda r: r["age"]<1 and 500e3<=r["fdv"]<3e6 and 80<=r["h1"]<300)
test("C (what you asked): mcap 30k-120k, 1h +50..200%, age 1-24h", lambda r: 1<=r["age"]<24 and 30e3<=r["fdv"]<120e3 and 50<=r["h1"]<200)
