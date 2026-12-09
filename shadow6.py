"""shadow6.py (read-only): every coin the scanner skipped at the safety stage in the last 6h, with live price now."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
rows = db.execute("SELECT chain,pool,symbol,reason,first_seen,price_usd,fdv,liq,score,risk FROM shadow WHERE first_seen>? ORDER BY first_seen DESC", (now-6*3600,)).fetchall()
print(len(rows), "coins blocked at the safety stage in the last 6h")
for ch, pool, sym, reason, t0, p0, fdv, liq, score, risk in rows:
    try: js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=25).json().get("pairs") or []
    except Exception: js = []
    time.sleep(1)
    n = "no live data"
    if js and p0:
        px = float(js[0].get("priceUsd") or 0); l = (js[0].get("liquidity") or {}).get("usd") or 0
        x = px / p0
        n = f"now {x:5.2f}x liq {l/1000:5.0f}k " + ("DEAD" if (x < 0.3 or l < 3000) else ("UP" if x >= 1.2 else ""))
    print(f"{T(t0)} {sym[:10]:10} {ch[:3]} {reason[:30]:30} mcap {(fdv or 0)/1000:5.0f}k liq {(liq or 0)/1000:4.0f}k score {score or 0:3.0f} risk {risk or 0:3.0f} | {n}")
