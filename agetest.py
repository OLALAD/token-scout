"""agetest.py (read-only): ETH/BSC radar pools - from the first tradeable snapshot (liq>=15k, buyers>=50, 1h>=10%), how did they do by age at that moment?
Paper rule: sell at 1.5x, stop at -30%, else last price. 'rugged' = liquidity under $3k at the last snapshot."""
import sqlite3
db = sqlite3.connect("tokens.db")
for tb in ("eth_radar", "bsc_radar"):
    try: pools = [r[0] for r in db.execute(f"select distinct pool from {tb}")]
    except Exception: print(tb, "none"); continue
    B = {"<2h": [], "2-6h": [], "6h+": []}
    for pool in pools:
        s = db.execute(f"select ts,age_h,liq,buyers,h1,price from {tb} where pool=? order by ts", (pool,)).fetchall()
        k = next((i for i, x in enumerate(s) if (x[2] or 0) >= 15000 and (x[3] or 0) >= 50 and (x[4] or 0) >= 10 and x[5]), None)
        if k is None or len(s) - k < 2: continue
        p0 = s[k][5]; age = s[k][1]; out = None
        for x in s[k + 1:]:
            if (x[2] or 0) < 3000: out = 0.0; break
            if x[5] >= 1.5 * p0: out = 1.5; break
            if x[5] <= 0.7 * p0: out = 0.7; break
        last = s[-1]; rug = (last[2] or 0) < 3000
        if out is None: out = min(last[5] / p0, 1.5)
        peak = max((x[5] for x in s[k:] if (x[2] or 0) >= 3000), default=p0) / p0
        B["<2h" if age < 2 else "2-6h" if age < 6 else "6h+"].append((out, rug, peak))
    print("==", tb)
    for b, v in B.items():
        if v: print(f"  age at first tradeable {b:5}: n={len(v):3d} | paper avg {sum(o for o,_,_ in v)/len(v):.2f}x | reached 1.5x {sum(p>=1.5 for _,_,p in v):3d} ({100*sum(p>=1.5 for _,_,p in v)//len(v)}%) | liquidity gone {sum(r for _,r,_ in v):3d} ({100*sum(r for _,r,_ in v)//len(v)}%)")
