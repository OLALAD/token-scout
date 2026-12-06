"""For skipped coins that we recorded as dead, check DexScreener for ALL pools of the same token."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
rows = db.execute("""SELECT s.chain, s.pool, s.symbol, s.reason, s.first_seen, s.price_usd FROM shadow s
  WHERE s.first_seen >= ? AND EXISTS (SELECT 1 FROM shadow_prices p WHERE p.chain=s.chain AND p.pool=s.pool
  AND p.ts>s.first_seen AND p.price_usd<1e-14) ORDER BY s.first_seen""", (time.time() - 86400,)).fetchall()
print("skipped coins recorded as dead:", len(rows))
S = {"solana": "solana", "base": "base", "bsc": "bsc", "eth": "ethereum"}
for ch, pool, sym, reason, t0, p0 in rows:
    try:
        r = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{S[ch]}/{pool}", timeout=15).json()
        pr = (r.get("pairs") or [None])[0]
        tok = pr["baseToken"]["address"] if pr else None
        pairs = []
        if tok:
            rr = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{tok}", timeout=15).json()
            pairs = rr.get("pairs") or []
        best = max(pairs, key=lambda x: (x.get("liquidity") or {}).get("usd") or 0) if pairs else None
        if best:
            b = best
            print(f"{sym[:10]:10} {reason[:22]:22} first-price {p0:.3e} | best pool now: {b['dexId']} liq {(b.get('liquidity') or {}).get('usd') or 0:,.0f} fdv {b.get('fdv') or 0:,.0f} price {float(b['priceUsd']):.3e} => {float(b['priceUsd'])/p0:.2f}x | pools {len(pairs)} | h24 {(b.get('priceChange') or {}).get('h24')}")
        else:
            print(f"{sym[:10]:10} no pairs found on DexScreener")
    except Exception as e:
        print(sym, "error", type(e).__name__)
    time.sleep(1)
