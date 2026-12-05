"""Compare what we recorded for each recent alert with what DexScreener shows right now."""
import sqlite3
import time

import requests

db = sqlite3.connect("tokens.db")
rows = db.execute("SELECT symbol, chain, pool, token, sent_at, price_usd, fdv FROM momentum_alerts "
                  "ORDER BY sent_at DESC LIMIT 8").fetchall()
slug = {"solana": "solana", "eth": "ethereum", "base": "base", "bsc": "bsc"}
for symbol, chain, pool, token, sent_at, entry, fdv0 in rows:
    last = db.execute("SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain=? AND pool=? "
                      "ORDER BY ts DESC LIMIT 1", (chain, pool)).fetchone()
    print("=====", symbol, chain, "| alerted mcap", round(fdv0 or 0))
    print("  tracked pool:", pool)
    if last:
        print(f"  our last record: {round((time.time()-last[0])/60)} min ago, mcap {round(last[2] or 0)}, liq {round(last[3] or 0)}")
    else:
        print("  our last record: none")
    try:
        r = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{token}", timeout=20)
        pairs = (r.json().get("pairs") or []) if r.status_code == 200 else []
    except Exception as e:
        print("  dexscreener failed:", type(e).__name__)
        continue
    pairs.sort(key=lambda p: -((p.get("liquidity") or {}).get("usd") or 0))
    print("  DexScreener pairs for this token:", len(pairs))
    for p in pairs[:4]:
        mark = "  <== OUR POOL" if p.get("pairAddress") == pool else ""
        print(f"   {p.get('dexId'):10} fdv {p.get('fdv')} mcap {p.get('marketCap')} liq "
              f"{(p.get('liquidity') or {}).get('usd')} price {p.get('priceUsd')} {p.get('pairAddress')[:8]}{mark}")
