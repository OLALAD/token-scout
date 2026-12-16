"""blocknames.py (read-only): coins blocked by the owner-balance rule, with what they did afterwards."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
rows = db.execute("SELECT symbol, chain, pool, fdv, liq, first_seen FROM shadow WHERE reason LIKE '%change holder balances%' ORDER BY first_seen DESC LIMIT 20").fetchall()
print("blocked by owner-balance rule:", len(rows))
for sym, ch, pool, fdv, liq, fs in rows:
    now = ""
    try:
        p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{'ethereum' if ch=='eth' else ch}/{pool}", timeout=20).json().get("pairs") or [None])[0]
        if p: now = f"now mcap ${p.get('fdv')} liq ${(p.get('liquidity') or {}).get('usd')}"
    except Exception: pass
    print(f"{sym:12} {ch:4} {time.strftime('%d %H:%M', time.localtime(fs+3600))} then mcap ${fdv:,.0f} liq ${liq:,.0f} | {now}")
