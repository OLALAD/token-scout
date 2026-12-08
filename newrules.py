"""newrules.py (read-only): alerts since 07:19 and live outcome of coins skipped by the new rules (too young, no big run, repeat wallets) using DexScreener now."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
now = time.time()
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
print("now", T(now))
print("alerts last 12h:", [(r[0], T(r[1])) for r in db.execute("SELECT symbol,sent_at FROM momentum_alerts WHERE sent_at>? ORDER BY sent_at", (now-12*3600,))])
print("skips by reason since 08 06:00 local:", db.execute("SELECT reason,COUNT(*) FROM shadow WHERE first_seen>? GROUP BY reason ORDER BY 2 DESC", (now-7*3600,)).fetchall())
rows = db.execute("SELECT chain,pool,symbol,reason,first_seen,price_usd,fdv FROM shadow WHERE reason IN ('too young','no big run','repeat wallets') AND first_seen>? AND price_usd>0 ORDER BY first_seen", (now-3*86400,)).fetchall()
print(len(rows), "coins skipped by new/memory rules in last 3 days")
for ch, pool, sym, reason, t0, p0, fdv in rows:
    try:
        js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/{pool}", timeout=25).json().get("pairs") or []
    except Exception: js = []
    time.sleep(1)
    if not js: print(f"{T(t0)} {sym[:10]:10} {reason:14} no live data"); continue
    p = js[0]; px = float(p.get("priceUsd") or 0); liq = (p.get("liquidity") or {}).get("usd") or 0
    x = px / p0
    verdict = "DEAD" if (x < 0.3 or liq < 3000) else ("PERFORMING" if x >= 1.2 else "flat")
    print(f"{T(t0)} {sym[:10]:10} {reason:14} mcap then {fdv/1000:5.0f}k | now {x:5.2f}x liq {liq/1000:5.0f}k mcap {(p.get('fdv') or 0)/1000:5.0f}k  {verdict}")
