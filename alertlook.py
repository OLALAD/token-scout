"""alertlook.py (read-only): when was BITPE / QWOJAK alerted, what happened since, and where each is now."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600))
DEX = {"solana": "solana", "eth": "ethereum", "bsc": "bsc", "base": "base"}
for sym in ("BITPE", "QWOJAK"):
    for ch, pool, sent, p0, fdv, score, risk in db.execute("select chain,pool,sent_at,price_usd,fdv,score,risk from momentum_alerts where upper(symbol)=? order by sent_at", (sym,)):
        print(f"== {sym} ({ch}) alerted {T(sent)} Lagos | alert price {p0:.3e} | mcap ${fdv/1e3:,.0f}k | score {score} risk {risk}")
        ps = [(t, p, l) for t, p, l in db.execute("select ts,price_usd,liquidity from alert_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)) if p]
        for t, p, l in ps[:: max(1, len(ps) // 8)]: print(f"   {T(t)}  {p/p0:5.2f}x  liq ${ (l or 0)/1e3:,.0f}k")
        if ps:
            good = [(p, t) for t, p, l in ps if (l or 0) >= 3000]
            if good: hi = max(good); print(f"   best real check: {hi[0]/p0:.2f}x at {T(hi[1])} | last check {ps[-1][1]/p0:.2f}x at {T(ps[-1][0])}")
        pk = db.execute("select high from alert_peaks where chain=? and pool=?", (ch, pool)).fetchone()
        if pk and pk[0]: print(f"   chart high since alert: {pk[0]/p0:.2f}x")
        for tb in ("profit_alerts", "exit_warnings"):
            try:
                for r in db.execute(f"select * from {tb} where chain=? and pool=?", (ch, pool)): print("  ", tb, r[2:])
            except Exception as e: pass
        try:
            d = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{DEX.get(ch, ch)}/{pool}", timeout=20).json()
            p = (d.get("pairs") or [None])[0]
            if p: print(f"   LIVE now: {float(p['priceUsd'])/p0:.2f}x | mcap ${float(p.get('fdv') or 0)/1e3:,.0f}k | liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k | 1h {p['priceChange'].get('h1')}% 6h {p['priceChange'].get('h6')}%")
        except Exception as e: print("   live check failed", type(e).__name__)
