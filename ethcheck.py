"""ethcheck.py (read-only): every ETH coin alerted/watched: alert mcap, best/last vs alert, live; plus ETH coins rejected and how they did."""
import sqlite3, time, requests
from collections import Counter
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600))
def live(pool):
    try:
        p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/ethereum/{pool}", timeout=20).json().get("pairs") or [None])[0]
        return p
    except Exception: return None
for tb, tag in (("momentum_alerts", "ALERT"), ("watch_alerts", "WATCH")):
    cols = [c[1] for c in db.execute(f"pragma table_info({tb})")]
    pc = "price_usd" if "price_usd" in cols else "price0"
    fc = "fdv" if "fdv" in cols else "fdv0"
    for pool, sym, sent, p0, fdv in db.execute(f"select pool,symbol,sent_at,{pc},{fc} from {tb} where chain='eth' order by sent_at").fetchall():
        ps = [(t, p, l) for t, p, l in db.execute("select ts,price_usd,liquidity from alert_prices where chain='eth' and pool=? and ts>=?", (pool, sent)) if p]
        best = max([p for t, p, l in ps if (l or 0) >= 5000] or [0]) / p0 if p0 else 0
        p = live(pool); time.sleep(1)
        ln = f"{float(p['priceUsd'])/p0:.2f}x mcap ${float(p.get('fdv') or 0)/1e3:,.0f}k liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k" if p and p.get("priceUsd") and p0 else "no live"
        print(f"{tag} {sym[:10]:10} {T(sent)} mcap ${fdv/1e3:,.0f}k | best {best:.2f}x | now {ln}")
rows = db.execute("select pool,symbol,first_seen,price0,fdv0,reason,age_h from candidates where chain='eth' and price0>0").fetchall()
print("\nETH coins seen:", len(rows), dict(Counter(r[5] for r in rows).most_common()))
al = {r[0] for r in db.execute("select pool from momentum_alerts where chain='eth' union select pool from watch_alerts where chain='eth'")}
out = []
for pool, sym, t, p0, fdv, reason, age in rows:
    if pool in al or reason == "age" and False: continue
    out.append((pool, sym, t, p0, fdv, reason, age))
out.sort(key=lambda r: -r[2])
print("\nlatest ETH rejects (live vs first seen):")
n = 0
for pool, sym, t, p0, fdv, reason, age in out[:60]:
    p = live(pool); time.sleep(1)
    if p and p.get("priceUsd"):
        x = float(p["priceUsd"]) / p0
        if x >= 1.5 and x < 500: print(f"  {x:5.2f}x {sym[:10]:10} seen {T(t)} ${fdv/1e3:,.0f}k age {age or 0:.0f}h | rejected: {reason} | now ${float(p.get('fdv') or 0)/1e3:,.0f}k liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k"); n += 1
print("rejects up 1.5x+ among latest 60:", n)
