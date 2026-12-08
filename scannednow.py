"""scannednow.py (read-only): live DexScreener price/liquidity now vs price when first seen, for coins seen in the last 6h."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
M = {"solana": "solana", "eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
rows = db.execute("SELECT chain,pool,symbol,first_seen,price0,liq0,age_h FROM candidates WHERE first_seen>? AND price0>0 ORDER BY first_seen", (now-6*3600,)).fetchall()
alerted = {(r[0], r[1]) for r in db.execute("SELECT chain,pool FROM momentum_alerts")}
skipped = {(r[0], r[1]): r[2] for r in db.execute("SELECT chain,pool,reason FROM shadow")}
out = []
by = {}
for r in rows: by.setdefault(r[0], []).append(r)
for ch, lst in by.items():
    for i in range(0, len(lst), 25):
        part = lst[i:i+25]
        url = f"https://api.dexscreener.com/latest/dex/pairs/{M.get(ch, ch)}/" + ",".join(r[1] for r in part)
        try: js = requests.get(url, timeout=25).json().get("pairs") or []
        except Exception as e: print("fetch failed", ch, e); continue
        pm = {p["pairAddress"].lower(): p for p in js}
        for _, pool, sym, t0, p0, l0, age in part:
            p = pm.get(pool.lower())
            if not p: out.append((sym, ch, pool, t0, None, None, None)); continue
            px = float(p.get("priceUsd") or 0); liq = (p.get("liquidity") or {}).get("usd") or 0
            out.append((sym, ch, pool, t0, px / p0, liq, p.get("fdv")))
        time.sleep(1.5)
T = lambda t: time.strftime("%H:%M", time.gmtime(t + 3600))
def tag(ch, pool): return "ALERTED" if (ch, pool) in alerted else skipped.get((ch, pool), "-")
seen = set(); lines = {"PERFORMING (now >= 1.2x of first-seen price, liq >= 10k)": [], "FLAT (0.5x-1.2x)": [], "DEAD/DYING (under 0.3x or liquidity under 3k)": [], "NO DATA (pair not found)": []}
for sym, ch, pool, t0, x, liq, fdv in sorted(out, key=lambda o: -o[3]):
    if (ch, pool) in seen: continue
    seen.add((ch, pool))
    s = f"{T(t0)} {sym[:10]:10} {ch[:3]} {tag(ch,pool)[:28]:28}"
    if x is None: lines["NO DATA (pair not found)"].append(s); continue
    s += f" now {x:5.2f}x liq {liq/1000:5.0f}k mcap {(fdv or 0)/1000:6.0f}k"
    if x < 0.3 or liq < 3000: lines["DEAD/DYING (under 0.3x or liquidity under 3k)"].append(s)
    elif x >= 1.2 and liq >= 10000: lines["PERFORMING (now >= 1.2x of first-seen price, liq >= 10k)"].append(s)
    else: lines["FLAT (0.5x-1.2x)"].append(s)
for k, v in lines.items():
    print("==", k, len(v))
    for s in v: print("  ", s)
