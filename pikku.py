"""pikku.py (read-only): PIKKU: when first seen vs when alerted, price path, why late."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M:%S", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "bsc": "bsc"}
pools = set()
for tb in ("momentum_alerts", "watch_alerts", "candidates", "shadow"):
    try:
        for r in db.execute(f"select chain,pool from {tb} where upper(symbol) like 'PIKKU%'"): pools.add(r)
    except Exception: pass
print("PIKKU pools:", pools)
for ch, pool in pools:
    print(f"\n=== {ch} {pool}")
    for tb, c in (("candidates", "first_seen,price0,fdv0,liq0,age_h,h1,reason"), ("shadow", "first_seen,price_usd,fdv,liq,score,risk,reason"), ("momentum_log", "ts,price_usd,fdv,liq,score,risk"), ("momentum_alerts", "sent_at,price_usd,fdv,score,risk"), ("watch_alerts", "sent_at,price_usd,fdv,reason"), ("alert_lag", "*")):
        try:
            rows = db.execute(f"select {c} from {tb} where chain=? and pool=? order by 1", (ch, pool)).fetchall()
            for r in rows[:5]: print(f"  {tb}:", [T(x) if isinstance(x, float) and x > 1.7e9 else x for x in r])
        except Exception as e: pass
    ps = db.execute("select ts,price_usd,liquidity from alert_prices where chain=? and pool=? order by ts", (ch, pool)).fetchall()
    for t, p, l in ps[:: max(1, len(ps) // 8)]: print(f"   check {T(t)} price {p:.3e} liq ${(l or 0)/1e3:,.0f}k")
    try:
        p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=20).json().get("pairs") or [None])[0]
        if p: print(f"  LIVE price {p.get('priceUsd')} mcap ${float(p.get('fdv') or 0)/1e3:,.0f}k liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k 1h {p['priceChange'].get('h1')}% 6h {p['priceChange'].get('h6')}% 24h {p['priceChange'].get('h24')}% created {time.strftime('%d %H:%M', time.gmtime((p.get('pairCreatedAt') or 0)/1000+3600))}")
    except Exception: pass
