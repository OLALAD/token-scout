"""chainvalue.py (read-only): what does each chain and each trending list contribute? (all time in the database)"""
import sqlite3, time
from collections import defaultdict
db = sqlite3.connect("tokens.db"); now = time.time()
print("PER CHAIN (all records): coins seen | passed first filters | normal alerts | watch messages")
seen = dict(db.execute("select chain,count(*) from candidates group by chain"))
passed = dict(db.execute("select chain,count(*) from candidates where reason='passed' group by chain"))
al = dict(db.execute("select chain,count(*) from momentum_alerts group by chain"))
wa = dict(db.execute("select chain,count(*) from watch_alerts group by chain"))
for c in ("solana", "base", "bsc", "eth"): print(f"  {c:7} seen {seen.get(c,0):5d} | passed {passed.get(c,0):4d} | alerts {al.get(c,0):3d} | watch {wa.get(c,0):3d}")
print("\nALERT OUTCOME PER CHAIN (alerts older than 3h): reached 1.5x | reached 2x | dead (liq<$1k)")
res = defaultdict(list)
for ch, pool, sym, sent, p0 in db.execute("select chain,pool,symbol,sent_at,price_usd from momentum_alerts where price_usd>0 and sent_at<?", (now - 3 * 3600,)):
    ps = db.execute("select price_usd, liquidity from alert_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall()
    ps = [p for p in ps if p[0] and (p[1] or 0) >= 3000]
    best = max([p[0] for p in ps], default=0) / p0
    last = db.execute("select liquidity from alert_prices where chain=? and pool=? order by ts desc limit 1", (ch, pool)).fetchone()
    res[ch].append((best, (last[0] if last and last[0] is not None else 0) < 1000))
for c, v in res.items():
    n = len(v); print(f"  {c:7} alerts {n:3d} | 1.5x {sum(b>=1.5 for b,_ in v):3d} ({100*sum(b>=1.5 for b,_ in v)//n}%) | 2x {sum(b>=2 for b,_ in v):3d} | dead {sum(d for _,d in v):3d} ({100*sum(d for _,d in v)//n}%)")
print("\nWATCH OUTCOME PER CHAIN: sent | reached 1.5x")
for ch, pool, sent, p0 in db.execute("select chain,pool,sent_at,price_usd from watch_alerts where price_usd>0 and sent_at<?", (now - 3 * 3600,)):
    ps = [p[0] for p in db.execute("select price_usd, liquidity from shadow_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)) if p[0] and (p[1] or 0) >= 3000]
    res[ch + "_w"].append((max(ps, default=0) / p0, False))
for c in ("solana_w", "base_w", "bsc_w", "eth_w"):
    v = res.get(c, [])
    if v: print(f"  {c[:-2]:7} watch {len(v):3d} | 1.5x {sum(b>=1.5 for b,_ in v)}")
print("\nrunners ($1M+, 2x) first seen per chain, from the earlier study window (last 7 days): see runnerstudy")
