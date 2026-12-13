"""ethday.py (read-only): all ETH coins the scanner looked at in the last 24h: rejection reasons, and which of them went up since."""
import sqlite3, time, requests
from collections import Counter
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = db.execute("select pool,symbol,first_seen,price0,fdv0,liq0,age_h,reason from candidates where chain='eth' and first_seen>? and price0>0 order by first_seen desc", (now - 86400,)).fetchall()
print(f"ETH coins logged in the last 24h: {len(rows)}")
print("first rejection reasons:", dict(Counter(r[7] for r in rows).most_common()))
big = [r for r in rows if r[4] and r[4] > 50e6]
print("of those, above $50M mcap:", len(big))
chk = [r for r in rows if r[7] != "mcap" and 20e3 <= (r[4] or 0) <= 50e6][:45]
print(f"checking {len(chk)} mid/small coins live...")
ups = []
for pool, sym, t, p0, fdv, liq, age, reason in chk:
    try: p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/ethereum/{pool}", timeout=20).json().get("pairs") or [None])[0]
    except Exception: p = None
    time.sleep(0.7)
    if p and p.get("priceUsd"):
        x = float(p["priceUsd"]) / p0
        lq = float((p.get("liquidity") or {}).get("usd") or 0)
        if x >= 1.5 and lq >= 5000: ups.append((x, sym, t, fdv, liq, age, reason, lq, float(p.get("fdv") or 0)))
print(f"\nup 1.5x+ now, with liquidity >= $5k: {len(ups)}")
for x, sym, t, fdv, liq, age, reason, lq, fn in sorted(ups, reverse=True): print(f"  {x:5.1f}x {sym[:12]:12} seen {T(t)} age {age or 0:.1f}h mcap ${fdv/1e3:,.0f}k liq ${liq/1e3:,.0f}k | rejected: {reason} | now ${fn/1e3:,.0f}k liq ${lq/1e3:,.0f}k")
