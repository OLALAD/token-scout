"""find2027.py (read-only): Ethereum pairs whose token symbol is 2027."""
import requests, time
seen = {}
for q in ("2027", "$2027", "2027 eth"):
    try: d = requests.get("https://api.dexscreener.com/latest/dex/search", params={"q": q}, timeout=25).json().get("pairs") or []
    except Exception as e: print("search failed", q, type(e).__name__); continue
    for p in d:
        if p.get("chainId") == "ethereum" and (p["baseToken"]["symbol"].upper().lstrip("$") == "2027" or p["baseToken"]["name"].strip() == "2027"): seen[p["pairAddress"]] = p
    time.sleep(1)
print("ETH pairs with ticker/name 2027:", len(seen))
for p in sorted(seen.values(), key=lambda x: -float((x.get("liquidity") or {}).get("usd") or 0))[:10]:
    pc = p.get("priceChange") or {}; tx = (p.get("txns") or {}).get("h1") or {}
    print(f"{p['baseToken']['symbol']} ({p['baseToken']['name']}) {p['dexId']} | token {p['baseToken']['address']} | pair {p['pairAddress']}\n   mcap ${float(p.get('fdv') or 0):,.0f} | liq ${float((p.get('liquidity') or {}).get('usd') or 0):,.0f} | vol24 ${float((p.get('volume') or {}).get('h24') or 0):,.0f} | 1h {pc.get('h1')}% 6h {pc.get('h6')}% 24h {pc.get('h24')}% | 1h buys/sells {tx.get('buys')}/{tx.get('sells')} | created {time.strftime('%d %b %H:%M', time.gmtime((p.get('pairCreatedAt') or 0)/1000 + 3600)) if p.get('pairCreatedAt') else '?'} Lagos")
