"""gradtest.py (read-only): do young Solana coins on PumpSwap (graduated from Pump.fun) do better than other young pools?
Population: Solana coins first seen with pool age <=6h, mcap $20k-$5M, liquidity >=$15k (what the age rule used to let in), tracked 24h+.
Entry = first time we saw them. Paper rule: sell 1.5x, stop -30%, rug = loss."""
import sqlite3, time, math, requests
db = sqlite3.connect("tokens.db"); now = time.time()
def sim(rows, p0):
    ps = [(t, p, l or 0) for t, p, l in rows if p]
    if not ps: return None
    for t, p, l in ps:
        if l < 3000: return 0.7 if p / p0 < 0.7 else min(p / p0, 1.5)
        if p >= 1.5 * p0: return 1.5
        if p <= 0.7 * p0: return 0.7
    return min(ps[-1][1] / p0, 1.5)
C = db.execute("select pool,symbol,first_seen,price0,fdv0,liq0,age_h,h1 from candidates where chain='solana' and age_h<=6 and fdv0>=20000 and fdv0<=5000000 and liq0>=15000 and price0>0 and first_seen<?", (now - 24 * 3600,)).fetchall()
print("young Solana coins that met the market rules:", len(C))
dex = {}
pools = [c[0] for c in C]
for i in range(0, len(pools), 30):
    try:
        j = requests.get("https://api.dexscreener.com/latest/dex/pairs/solana/" + ",".join(pools[i:i + 30]), timeout=25).json()
        for p in j.get("pairs") or []: dex[p["pairAddress"]] = p.get("dexId")
    except Exception as e: print("batch failed", type(e).__name__)
    time.sleep(0.4)
print("dex known for:", len(dex), "| venues:", {d: list(dex.values()).count(d) for d in set(dex.values())})
data = []
for pool, sym, fs, p0, f0, l0, age, h1 in C:
    d = dex.get(pool)
    if not d: continue
    r = sim(db.execute("select ts,price_usd,liquidity from candidate_prices where chain='solana' and pool=? and ts>=? order by ts", (pool, fs)).fetchall(), p0)
    if r is not None: data.append(dict(dex=d, out=r, h1=h1 or 0, age=age))
def stat(g):
    n = len(g); xs = [x["out"] for x in g]; m = sum(xs) / n; sd = math.sqrt(sum((x - m) ** 2 for x in xs) / max(n - 1, 1)); return n, m, sd / math.sqrt(n), 100 * sum(x >= 1.5 for x in xs) // n
def show(name, g):
    if len(g) < 5: print(f"  {name:38} n={len(g)} (too few)"); return
    n, m, se, w = stat(g); print(f"  {name:38} n={n:3d} | paper {m:.2f}x +/-{se:.2f} | hit 1.5x {w}%" + ("  (thin)" if n < 15 else ""))
print("\nALL young coins, by venue:")
for d in sorted({x["dex"] for x in data}): show(d, [x for x in data if x["dex"] == d])
grad = [x for x in data if x["dex"] == "pumpswap"]; other = [x for x in data if x["dex"] != "pumpswap"]
print("\nGRADUATED (pumpswap) vs OTHER:"); show("graduated, any momentum", grad); show("other venues", other)
print("\nWITH momentum (1h change at first sight >= +5%):")
show("graduated + momentum", [x for x in grad if x["h1"] >= 5]); show("other + momentum", [x for x in other if x["h1"] >= 5])
print("\nWITH stronger momentum (1h >= +20%):")
show("graduated + strong momentum", [x for x in grad if x["h1"] >= 20]); show("other + strong momentum", [x for x in other if x["h1"] >= 20])
print("\nby pool age at first sight (graduated only):")
for lo, hi in ((0, 1), (1, 3), (3, 6)): show(f"pool age {lo}-{hi}h", [x for x in grad if lo <= x["age"] < hi])
