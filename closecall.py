"""closecall.py (read-only): newest alerts, and the coins skipped in the last 7h that came closest to passing (real liquidity, listed with live price)."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
print("now", T(now), "| newest alert:", db.execute("SELECT symbol,sent_at FROM momentum_alerts ORDER BY sent_at DESC LIMIT 1").fetchone())
rows = db.execute("SELECT chain,pool,symbol,reason,first_seen,price_usd,fdv,liq,score,risk FROM shadow WHERE first_seen>? AND liq>=15000 AND fdv>=20000 ORDER BY first_seen DESC", (now-7*3600,)).fetchall()
print(len(rows), "skipped coins with liquidity >= $15k and mcap >= $20k:")
for ch, pool, sym, reason, t0, p0, fdv, liq, score, risk in rows:
    try: js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=25).json().get("pairs") or []
    except Exception: js = []
    time.sleep(1)
    now_s = "no live data"
    if js and p0:
        px = float(js[0].get("priceUsd") or 0); l = (js[0].get("liquidity") or {}).get("usd") or 0
        now_s = f"now {px/p0:5.2f}x liq {l/1000:5.0f}k"
    print(f"{T(t0)} {sym[:10]:10} {ch[:3]} {reason[:26]:26} mcap {fdv/1000:5.0f}k liq {liq/1000:4.0f}k score {score or 0:3.0f} risk {risk or 0:3.0f} | {now_s}")
