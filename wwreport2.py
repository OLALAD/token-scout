"""wwreport2.py (read-only): stricter wallet-watch test. Signal = top-10 holders sold >=10% of supply (or creator sold >=1%). Did liquidity then fall 30%+ within 3h? And how often did it fall with no signal first?"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
coins = db.execute("select chain,pool,min(ts),count(distinct ts) from ww_snap group by chain,pool having count(distinct ts)>=8").fetchall()
tot = fell = 0; sig = sig_fell3 = sig_fell_any = sig_held = 0; fell_nosig = fell_sig_first = fell_sig_first_30 = 0
for ch, pool, t0, n in coins:
    snaps = {}
    for ts, kind, w, pct in db.execute("select ts,kind,wallet,pct from ww_snap where chain=? and pool=? order by ts", (ch, pool)): snaps.setdefault(ts, {}).setdefault(kind, {})[w] = pct
    tss = sorted(snaps); base = snaps[tss[0]]; btop = base.get("top", {}); bcr = sum(base.get("creator", {}).values())
    if sum(btop.values()) < 1: continue          # no holder data (GoPlus gave none)
    sigt = None
    for ts in tss[1:]:
        cur = snaps[ts]; ct = cur.get("top", {})
        sold = sum(max(0, p - ct.get(w, min(ct.values()) if (ch != "solana" and ct) else 0)) for w, p in btop.items())
        crs = bcr - sum(cur.get("creator", {}).values())
        if sold >= 10 or crs >= 1: sigt = ts; break
    liq0 = None; drop = None
    for tb in ("alert_prices", "shadow_prices"):
        for ts, l in db.execute(f"select ts,liquidity from {tb} where chain=? and pool=? and ts>=? order by ts", (ch, pool, t0 - 3600)):
            if l is None or l <= 0: continue
            if liq0 is None: liq0 = l
            if l < 0.7 * liq0 and drop is None and ts >= t0: drop = ts
        if liq0: break
    if not liq0: continue
    tot += 1
    if drop: fell += 1
    if sigt:
        sig += 1
        if drop and drop >= sigt:
            sig_fell_any += 1
            if drop - sigt <= 3 * 3600: sig_fell3 += 1
            if drop - sigt >= 1800: fell_sig_first_30 += 1
        elif not drop: sig_held += 1
    if drop and (not sigt or sigt > drop): fell_nosig += 1
    if drop and sigt and sigt <= drop: fell_sig_first += 1
print(f"coins with holder data and liquidity track: {tot}")
print(f"liquidity fell 30%+ at some point: {fell} ({100*fell//max(tot,1)}%)")
print(f"signal fired (top10 sold >=10% or creator sold >=1%): {sig}")
print(f"  of those, liquidity then fell within 3h: {sig_fell3} | fell later: {sig_fell_any - sig_fell3} | liquidity never fell: {sig_held} | fell before signal: {sig - sig_fell_any - sig_held}")
print(f"liquidity fell and signal came FIRST: {fell_sig_first} (with 30+ min warning: {fell_sig_first_30})")
print(f"liquidity fell and NO signal first: {fell_nosig}")
