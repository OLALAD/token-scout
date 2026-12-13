"""clawdeexit.py (read-only): history of CLAWDE (any chain): alerts, watch, exit warnings, price/liquidity path, radar."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
pools = set()
for tb in ("candidates", "momentum_alerts", "watch_alerts", "shadow"):
    try:
        for r in db.execute(f"select chain,pool from {tb} where upper(symbol) like 'CLAWDE%'"): pools.add(r)
    except Exception as e: print(tb, "n/a")
try:
    for (p,) in db.execute("select distinct pool from eth_radar where upper(symbol) like 'CLAWDE%'"): pools.add(("eth", p))
except Exception: pass
print("CLAWDE pools:", pools)
for ch, pool in pools:
    print(f"\n=== {ch} {pool}")
    for tb, c in (("momentum_alerts", "sent_at,fdv,score,risk"), ("watch_alerts", "sent_at,fdv,reason"), ("exit_warnings", "*"), ("profit_alerts", "*")):
        try:
            cur = db.execute(f"select {c} from {tb} where chain=? and pool=?", (ch, pool)); 
            for r in cur.fetchall(): print(f"  {tb}:", [T(x) if isinstance(x, float) and x > 1.7e9 else x for x in r])
        except Exception as e: pass
    ps = db.execute("select ts,price_usd,liquidity from alert_prices where chain=? and pool=? order by ts", (ch, pool)).fetchall()
    if ps:
        p0 = ps[0][1]; print("  tracked checks:", len(ps), f"| from {T(ps[0][0])} to {T(ps[-1][0])} | liq min ${min(l or 0 for _,_,l in ps)/1e3:,.0f}k max ${max(l or 0 for _,_,l in ps)/1e3:,.0f}k | price x vs first: min {min(p/p0 for _,p,_ in ps if p):.2f} max {max(p/p0 for _,p,_ in ps if p):.2f}")
    if ch == "eth":
        rs = db.execute("select ts,fdv,liq,buyers from eth_radar where pool=? order by ts", (pool,)).fetchall()
        if rs: print("  radar:", len(rs), "snaps | liq min/max $%dk/$%dk | mcap min/max $%dk/$%dk" % (min(r[2] for r in rs)/1e3, max(r[2] for r in rs)/1e3, min(r[1] for r in rs)/1e3, max(r[1] for r in rs)/1e3))
        for r in rs[::3][-8:]: print("    ", T(r[0]), f"mcap ${r[1]/1e3:,.0f}k liq ${r[2]/1e3:,.0f}k buyers {r[3]}")
    try:
        p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{ {'eth':'ethereum'}.get(ch, ch) }/{pool}", timeout=20).json().get("pairs") or [None])[0]
        if p: print(f"  LIVE: ${float(p.get('fdv') or 0)/1e3:,.0f}k mcap, liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k, 1h {p['priceChange'].get('h1')}% 6h {p['priceChange'].get('h6')}% 24h {p['priceChange'].get('h24')}% | token {p['baseToken']['address']}")
    except Exception: pass
