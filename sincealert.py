"""sincealert.py (read-only): every coin first seen since the last normal alert (09:23 Lagos Dec 10): scanner reason, price when first seen vs live now."""
import sqlite3, time, requests
from collections import Counter
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
start = now - (now - (time.mktime(time.strptime("2026-12-10 08:23", "%Y-%m-%d %H:%M")) - time.timezone))
start = time.mktime(time.strptime("2026-12-10 08:23", "%Y-%m-%d %H:%M")) - time.timezone  # 08:23 UTC
M = {"solana": "solana", "eth": "ethereum", "bsc": "bsc", "base": "base"}
rows = db.execute("select chain,pool,symbol,first_seen,price0,fdv0,liq0,age_h,h1,reason from candidates where first_seen>? and price0>0 order by first_seen", (start,)).fetchall()
print(f"coins first seen since {T(start)} Lagos: {len(rows)}")
print("first rejection reasons:", dict(Counter(r[9] for r in rows).most_common()))
alerted = {(r[0], r[1]) for r in db.execute("select chain,pool from momentum_alerts where sent_at>?", (start,))} | {(r[0], r[1]) for r in db.execute("select chain,pool from watch_alerts where sent_at>?", (start,))}
live = {}
by = {}
for r in rows: by.setdefault(r[0], []).append(r[1])
for ch, pools in by.items():
    for i in range(0, len(pools), 30):
        try:
            d = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/" + ",".join(pools[i:i+30]), timeout=25).json()
            for p in d.get("pairs") or []: live[(ch, p["pairAddress"])] = p
        except Exception as e: print("live lookup failed", ch, type(e).__name__)
        time.sleep(1.2)
out = []
for ch, pool, sym, t, p0, fdv, liq, age, h1, reason in rows:
    p = live.get((ch, pool))
    if not p or not p.get("priceUsd"): out.append((None, sym, ch, t, fdv, liq, age, h1, reason, "no live data")); continue
    x = float(p["priceUsd"]) / p0
    out.append((x, sym, ch, t, fdv, liq, age, h1, reason, f"now ${float(p.get('fdv') or 0)/1e3:,.0f}k liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k"))
good = sorted([o for o in out if o[0] and 0 < o[0] < 500], key=lambda o: -o[0])
print("\nbest movers since first seen (live price / price when first seen):")
for x, sym, ch, t, fdv, liq, age, h1, reason, now_s in good[:12]:
    print(f"  {x:5.2f}x {sym[:12]:12} {ch[:3]} seen {T(t)} at ${fdv/1e3:,.0f}k age {age or 0:.1f}h 1h {h1 or 0:+.0f}% | scanner: {reason} | {now_s}")
print("\nup 30%+:", sum(1 for o in good if o[0] >= 1.3), "| up 100%+:", sum(1 for o in good if o[0] >= 2), "| down 50%+:", sum(1 for o in good if o[0] <= .5), "| no live data:", sum(1 for o in out if o[0] is None))
print("sent to you since then:", len(alerted))
