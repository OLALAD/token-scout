"""wwreport.py (read-only): for coins with wallet snapshots, when did insiders sell versus when liquidity fell 30%?"""
import sqlite3, time
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600))
coins = db.execute("select chain,pool,min(ts),max(ts),count(distinct ts) from ww_snap group by chain,pool order by min(ts)").fetchall()
print("coins with snapshots:", len(coins))
sold_first = liq_first = same = none = 0
for ch, pool, t0, t1, n in coins:
    sym = (db.execute("select symbol from momentum_alerts where chain=? and pool=? union select symbol from watch_alerts where chain=? and pool=? limit 1", (ch, pool, ch, pool)).fetchone() or ["?"])[0]
    snaps = {}
    for ts, kind, w, pct in db.execute("select ts,kind,wallet,pct from ww_snap where chain=? and pool=? order by ts", (ch, pool)): snaps.setdefault(ts, {}).setdefault(kind, {})[w] = pct
    tss = sorted(snaps); base = snaps[tss[0]]
    btop = base.get("top", {}); bsum = sum(btop.values()); bcr = sum(base.get("creator", {}).values())
    first_sell = None; rows = []
    for ts in tss[1:]:
        cur = snaps[ts]; ct = cur.get("top", {})
        sold = sum(max(0, p - ct.get(w, 0)) for w, p in btop.items()) if ch == "solana" else sum(max(0, p - ct.get(w, min(ct.values()) if ct else 0)) for w, p in btop.items())
        crs = bcr - sum(cur.get("creator", {}).values())
        rows.append((ts, sold, crs))
        if first_sell is None and (sold >= 2 or crs >= 1): first_sell = ts
    liq0 = db.execute("select liquidity from alert_prices where chain=? and pool=? and ts>=? and liquidity>0 order by ts limit 1", (ch, pool, t0 - 3600)).fetchone() or db.execute("select liquidity from shadow_prices where chain=? and pool=? and ts>=? and liquidity>0 order by ts limit 1", (ch, pool, t0 - 3600)).fetchone()
    liq_drop = None
    if liq0:
        for tb in ("alert_prices", "shadow_prices"):
            for ts, l in db.execute(f"select ts,liquidity from {tb} where chain=? and pool=? and ts>=? order by ts", (ch, pool, t0)):
                if l is not None and l < 0.7 * liq0[0]: liq_drop = ts; break
            if liq_drop: break
    verdict = "no insider sell, no liquidity drop" if not first_sell and not liq_drop else "liquidity fell, NO insider sell seen first" if liq_drop and (not first_sell or first_sell > liq_drop) else "insiders sold BEFORE liquidity fell" if first_sell and liq_drop else "insiders sold, liquidity held"
    if first_sell and liq_drop and first_sell < liq_drop: sold_first += 1
    elif liq_drop and (not first_sell or first_sell >= liq_drop): liq_first += 1
    else: none += 1
    lead = f" (lead {(liq_drop-first_sell)/60:.0f} min)" if first_sell and liq_drop and first_sell < liq_drop else ""
    print(f"  {sym:10} {ch:6} {T(t0)} | {n} snaps | top10 {bsum:.0f}% creator {bcr:.1f}% | last check: top sold {rows[-1][1]:.1f}% creator -{rows[-1][2]:.1f}% | {verdict}{lead}" if rows else f"  {sym:10} {ch:6} {T(t0)} | 1 snap only")
print(f"\nliquidity fell after insider sale (usable warning): {sold_first} | liquidity fell with no insider sale seen first: {liq_first} | other: {none}")
print("Need 15+ coins where liquidity fell before judging.")
