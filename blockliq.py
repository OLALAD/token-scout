"""blockliq.py (read-only): coins stopped by 'liquidity above market cap': how did they do afterwards (real checks only)?"""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "bsc": "bsc", "base": "base"}
rows = {}
for ch, pool, sym, t, p0, fdv, liq, sc, rk in db.execute("select chain,pool,symbol,first_seen,price_usd,fdv,liq,score,risk from shadow where reason='liquidity above market cap' and price_usd>0 order by first_seen"):
    rows.setdefault((ch, pool), (sym, t, p0, fdv, liq, sc, rk))
print(len(rows), "distinct coins blocked by this rule since records began")
by = {}
for (ch, pool) in rows: by.setdefault(ch, []).append(pool)
live = {}
for ch, pools in by.items():
    for i in range(0, len(pools), 30):
        try:
            for p in (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch,ch)}/" + ",".join(pools[i:i+30]), timeout=25).json().get("pairs") or []): live[(ch, p["pairAddress"])] = p
        except Exception as e: print("live failed", type(e).__name__)
        time.sleep(1.2)
res = []
for (ch, pool), (sym, t, p0, fdv, liq, sc, rk) in rows.items():
    pk = [r[0] for r in db.execute("select price_usd from shadow_prices where chain=? and pool=? and ts>? and liquidity>=3000 and price_usd>1e-12", (ch, pool, t))]
    best = max(pk) / p0 if pk else None
    p = live.get((ch, pool)); lv = p and p.get("priceUsd") and float(p["priceUsd"]) / p0
    lq = float((p.get("liquidity") or {}).get("usd") or 0) if p else None
    res.append((best, lv, lq, sym, ch, t, fdv, liq, sc))
ok = [r for r in res if r[0] is not None and r[0] < 500]
print(f"with real price checks: {len(ok)}")
for best, lv, lq, sym, ch, t, fdv, liq, sc in sorted(ok, key=lambda r: -r[0])[:16]:
    print(f"  {sym[:10]:10} {ch[:3]} skipped {T(t)} at ${fdv/1e3:,.0f}k (liq ${liq/1e3:,.0f}k, score {sc:.0f}) | best seen {best:.2f}x | now {('%.2fx' % lv) if lv else 'n/a'} liq ${((lq or 0)/1e3):,.0f}k")
n = len(ok)
if n:
    print(f"\nreached 1.5x: {sum(r[0]>=1.5 for r in ok)}/{n} | 2x: {sum(r[0]>=2 for r in ok)}/{n} | 3x: {sum(r[0]>=3 for r in ok)}/{n}")
    dead = [r for r in ok if r[2] is not None and r[2] < 1000]
    print(f"dead now (liq under $1k): {len(dead)}/{n} | above skip price now: {sum(1 for r in ok if r[1] and r[1] > 1)}/{n}")
    sm = [r for r in ok if r[6] < 120e3]
    print(f"of those skipped under $120k mcap: n={len(sm)}, reached 1.5x {sum(r[0]>=1.5 for r in sm)}, 2x {sum(r[0]>=2 for r in sm)}")
