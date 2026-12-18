"""clustertest.py (read-only): run the cluster check on recent Solana alerted/watched coins and compare with what happened to them."""
import sqlite3, time, requests
import cluster
db = sqlite3.connect("tokens.db")
pools = db.execute("select distinct chain,pool,symbol,sent_at from (select chain,pool,symbol,sent_at from momentum_alerts union all select chain,pool,symbol,sent_at from watch_alerts) where chain='solana' order by sent_at desc limit 40").fetchall()
done = 0
for ch, pool, sym, sent in pools:
    if done >= 14: break
    try:
        p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/solana/{pool}", timeout=20).json().get("pairs") or [None])[0]
        pr = db.execute("select price_usd,liquidity from shadow_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall()
        outcome = ""
        if pr and pr[0][0]:
            pk = max(x[0] for x in pr if (x[1] or 0) >= 3000) / pr[0][0] if any((x[1] or 0) >= 3000 for x in pr) else 0
            outcome = f"| peak {pk:.2f}x, last {pr[-1][0]/pr[0][0]:.2f}x, liq ${pr[-1][1] or 0:,.0f}"
        if not p: print(f"{sym[:12]:12} pool gone {outcome}"); continue
        mint = p["baseToken"]["address"]
        r = cluster.check(mint); done += 1
        print(f"{sym[:12]:12} {r['summary']} {outcome}")
    except Exception as e:
        print(sym, "err", type(e).__name__)
