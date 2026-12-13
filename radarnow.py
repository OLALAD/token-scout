"""radarnow.py (read-only): ETH radar pools ranked by momentum (latest snapshot, junk filtered)."""
import sqlite3, time
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
rows = []
for pool in [r[0] for r in db.execute("select distinct pool from eth_radar")]:
    s = db.execute("select ts,symbol,age_h,fdv,liq,h1,h6,buys,sells,buyers,vol1,price from eth_radar where pool=? order by ts", (pool,)).fetchall()
    f, l = s[0], s[-1]
    if l[0] < now - 1800: continue     # stale: not seen in the last 30 min (dropped out of the list, often a rug)
    if l[4] < 10000 or l[9] < 10 or l[3] > 50e6 or l[3] < 20000: continue     # junk filter: liq>=10k, buyers>=10, mcap 20k-50M
    if "WBTC" in l[1] or "USDC" in l[1] or "USDT" in l[1] and "/ WETH" not in l[1]: pass
    grow = (l[11] / f[11]) if f[11] else 0
    rows.append((l[5], pool, f, l, grow, len(s)))
rows.sort(key=lambda r: -(r[0] or 0))
print(f"radar pools passing the junk filter: {len(rows)} (last snapshot {T(max(r[3][0] for r in rows)) if rows else '-'} Lagos)")
for h1, pool, f, l, grow, n in rows[:15]:
    print(f"{l[1][:20]:20} age {l[2]:.1f}h | mcap ${l[3]/1e3:,.0f}k liq ${l[4]/1e3:,.0f}k | 1h {h1:+.0f}% 6h {l[6]:+.0f}% | buyers {l[9]} buys/sells {l[7]}/{l[8]} vol1 ${l[10]/1e3:,.0f}k | since first seen {grow:.2f}x ({n} snaps) | {pool}")
