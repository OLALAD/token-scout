"""blockperf.py (read-only): coins blocked/watched today: price when first seen vs live now."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "bsc": "bsc", "base": "base"}
names = {"Zeroetch","ARIA","Punch","Sakura","Koji","PREDICT","Pnut","LDR","FIONA","Poppy","RATS","TWO","bob","FINE","VEPE","MOONCAT","ZETA","SCHRO","FROG"}
for sym in sorted(names):
    for ch, pool, t, p0, fdv, reason in db.execute("select chain,pool,first_seen,price0,fdv0,reason from candidates where symbol=? and first_seen>? and price0>0 order by first_seen desc limit 1", (sym, time.time()-3*86400)):
        try:
            p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M[ch]}/{pool}", timeout=20).json().get("pairs") or [None])[0]
        except Exception: p = None
        hi = db.execute("select max(price_usd) from candidate_prices where chain=? and pool=? and liquidity>=3000", (ch, pool)).fetchone()[0] if True else None
        if p and p.get("priceUsd"):
            print(f"{sym:9} {ch[:3]} seen {T(t)} ${fdv/1e3:,.0f}k | now {float(p['priceUsd'])/p0:.2f}x, mcap ${float(p.get('fdv') or 0)/1e3:,.0f}k, liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k | best check {(hi or 0)/p0:.2f}x")
        else: print(f"{sym:9} {ch[:3]} seen {T(t)} ${fdv/1e3:,.0f}k | no live data")
        time.sleep(1)
