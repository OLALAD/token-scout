"""coinsent.py (read-only): every message sent for CLAWDE, VEPE, REVBTC and where each coin is now."""
import sqlite3, time, json, urllib.request
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
SYMS = ("CLAWDE", "VEPE", "REVBTC", "RBTC")
DEX = {"solana": "solana", "eth": "ethereum", "bsc": "bsc", "base": "base"}
for sym in SYMS:
    pools = set()
    for tbl in ("momentum_alerts", "watch_alerts"):
        try:
            for ch, pool in db.execute(f"select chain,pool from {tbl} where upper(symbol)=?", (sym,)): pools.add((ch, pool))
        except Exception: pass
    for ch, pool in pools:
        print(f"== {sym} ({ch}) {pool}")
        for tbl, cols in (("momentum_alerts", "sent_at,score,risk,price_usd,fdv"), ("watch_alerts", "sent_at,reason,price_usd,fdv")):
            try:
                for r in db.execute(f"select {cols} from {tbl} where chain=? and pool=?", (ch, pool)): print("  ", tbl, T(r[0]), r[1:])
            except Exception: pass
        for tbl in ("exit_warnings", "profit_alerts"):
            try:
                for r in db.execute(f"select kind, ts from {tbl} where chain=? and pool=?", (ch, pool)): print("  ", tbl, T(r[1]), r[0])
            except Exception as e: print("  ", tbl, e)
        try:
            ps = db.execute("select ts, price_usd, liquidity from shadow_prices where chain=? and pool=? order by ts", (ch, pool)).fetchall()
            ps = [p for p in ps if p[1]]
            if ps: print(f"   saved checks: {len(ps)} | first {ps[0][1]:.3e} | max {max(p[1] for p in ps):.3e} | last {ps[-1][1]:.3e} at {T(ps[-1][0])}, liq ${ps[-1][2] or 0:,.0f}")
        except Exception as e: print("   shadow_prices", e)
        try:
            d = json.load(urllib.request.urlopen(f"https://api.dexscreener.com/latest/dex/pairs/{DEX.get(ch, ch)}/{pool}", timeout=20))
            p = (d.get("pairs") or [None])[0]
            if p: print(f"   LIVE: price {p.get('priceUsd')} | mcap ${p.get('fdv') or 0:,.0f} | liq ${(p.get('liquidity') or {}).get('usd') or 0:,.0f} | 1h {p['priceChange'].get('h1')}% 6h {p['priceChange'].get('h6')}%")
        except Exception as e: print("   live check failed:", type(e).__name__)
