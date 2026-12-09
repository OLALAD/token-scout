"""jose.py (read-only): CA and live numbers for the coin JOSE blocked as too young."""
import sqlite3, requests
db = sqlite3.connect("tokens.db")
for ch, pool, sym, price in db.execute("SELECT chain,pool,symbol,price_usd FROM shadow WHERE symbol='JOSE' ORDER BY first_seen DESC LIMIT 2"):
    js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/solana/{pool}", timeout=25).json().get("pairs") or []
    print("pool:", pool)
    if js:
        p = js[0]
        print("CA:", p["baseToken"]["address"])
        print("now", p.get("priceUsd"), "| mcap", p.get("marketCap") or p.get("fdv"), "| liq", (p.get("liquidity") or {}).get("usd"), "| change h1/h6", p.get("priceChange", {}).get("h1"), p.get("priceChange", {}).get("h6"), "| socials", [s["type"] for s in (p.get("info") or {}).get("socials", [])])
