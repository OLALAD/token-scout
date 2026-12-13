"""calylive.py (read-only): live mcap/liquidity of every coin named CALYPSO* we have seen."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
M = {"eth": "ethereum", "solana": "solana", "bsc": "bsc", "base": "base"}
rows = db.execute("select chain,pool,min(first_seen) from candidates where upper(symbol) like 'CALYPSO%' group by chain,pool").fetchall()
out = []
for chain, pool, t in rows:
    try:
        p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(chain, chain)}/{pool}", timeout=20).json().get("pairs") or [None])[0]
    except Exception: p = None
    time.sleep(0.8)
    if p: out.append((float(p.get("fdv") or 0), chain, pool, p["baseToken"]["symbol"], p["baseToken"]["address"], float((p.get("liquidity") or {}).get("usd") or 0), (p.get("priceChange") or {}).get("h1"), (p.get("priceChange") or {}).get("h24"), time.strftime("%d %H:%M", time.gmtime(t + 3600))))
for fdv, chain, pool, sym, addr, liq, h1, h24, seen in sorted(out, reverse=True)[:8]:
    print(f"${fdv/1e3:,.0f}k mcap | liq ${liq/1e3:,.0f}k | 1h {h1}% 24h {h24}% | {sym} {chain} | seen {seen} | token {addr} | pool {pool}")
print("checked", len(rows), "pools,", len(out), "with live data")
