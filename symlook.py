"""symlook.py (read-only): everything the scanner recorded about coins named CHADMAS, plus live DexScreener data."""
import sqlite3, time, requests
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
db = sqlite3.connect("tokens.db")
pools = set()
for tb, cols, tc in (("momentum_alerts", "chain,pool,symbol,sent_at,fdv", "sent_at"), ("watch_alerts", "chain,pool,symbol,sent_at,fdv,reason", "sent_at"), ("shadow", "chain,pool,symbol,first_seen,fdv,liq,score,risk,reason", "first_seen"), ("candidates", "chain,pool,symbol,first_seen,fdv0,liq0,age_h,h1,reason", "first_seen")):
    try:
        for r in db.execute(f"select {cols} from {tb} where upper(symbol) like '%CHADMAS%' order by {tc}").fetchall():
            pools.add((r[0], r[1])); print(tb, r[0], r[2], T(r[3]), r[4:])
    except Exception as e: print(tb, "err", e)
for ch, pool in sorted(pools):
    try:
        rows = db.execute("select ts,price_usd,liquidity from shadow_prices where chain=? and pool=? order by ts", (ch, pool)).fetchall()
        if rows:
            p0 = rows[0][1]; pk = max(rows, key=lambda x: x[1] or 0)
            print(f"price track {ch} {pool[:10]}: {len(rows)} pts, first {T(rows[0][0])} peak {pk[1]/p0:.2f}x at {T(pk[0])}, last {rows[-1][1]/p0:.2f}x liq ${rows[-1][2]:,.0f}")
    except Exception as e: print("track err", e)
j = requests.get("https://api.dexscreener.com/latest/dex/search", params={"q": "CHADMAS"}, timeout=25).json()
ps = [p for p in j.get("pairs", []) if p["baseToken"]["symbol"].upper().startswith("CHADMAS") and p["chainId"] in ("solana", "ethereum", "bsc")]
ps.sort(key=lambda p: -((p.get("liquidity") or {}).get("usd") or 0))
for p in ps[:8]:
    print(f"LIVE {p['chainId']:8} {p['baseToken']['symbol'][:12]:12} {p['baseToken']['address']} pair {p['pairAddress'][:12]} mcap ${p.get('fdv')} liq ${(p.get('liquidity') or {}).get('usd')} 1h {p['priceChange'].get('h1')}% 6h {p['priceChange'].get('h6')}% 24h {p['priceChange'].get('h24')}% buys/sells1h {p['txns']['h1']['buys']}/{p['txns']['h1']['sells']} created {time.strftime('%d %H:%M', time.gmtime(p['pairCreatedAt']/1000+3600)) if p.get('pairCreatedAt') else '?'}")
