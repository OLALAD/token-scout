"""robuxca.py (read-only): token address + live data of the ROBUX ETH pool(s)."""
import requests, sqlite3
db = sqlite3.connect("tokens.db")
pools = {r[0] for r in db.execute("select distinct pool from eth_radar where symbol like 'ROBUX%'")}
print("ROBUX pools in radar:", pools)
for pool in pools:
    p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/ethereum/{pool}", timeout=20).json().get("pairs") or [None])[0]
    if not p: print(pool, "no live data"); continue
    b, q = p["baseToken"], p["quoteToken"]
    print(f"pool {pool}\n  TOKEN (CA): {b['address']}  symbol {b['symbol']} name {b['name']}\n  quote {q['symbol']} | dex {p.get('dexId')} | price ${p.get('priceUsd')} | mcap ${float(p.get('fdv') or 0):,.0f} | liq ${float((p.get('liquidity') or {}).get('usd') or 0):,.0f} | 1h {p['priceChange'].get('h1')}% 6h {p['priceChange'].get('h6')}% 24h {p['priceChange'].get('h24')}%")
