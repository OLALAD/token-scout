"""whylate.py (read-only): live data + what the scanner recorded for one pool, to explain a late alert."""
import sqlite3, time, requests
POOL = "0xc08d73f0e4cbe68d4ff067d93ec877734afe7acb32e7148934e42c6e6d780b09"; TOK = "0xf64ca2d3860514e3fea787d0aa94dcd9d3beb759"
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/ethereum/{POOL}", timeout=20).json().get("pairs") or [None])[0]
if p: print(f"LIVE: {p['baseToken']['symbol']} mcap ${p.get('fdv')} liq ${(p.get('liquidity') or {}).get('usd')} price {p.get('priceUsd')} | 5m {p['priceChange'].get('m5')}% 1h {p['priceChange'].get('h1')}% 6h {p['priceChange'].get('h6')}% | 1h buys/sells {p['txns']['h1']['buys']}/{p['txns']['h1']['sells']} | created {time.strftime('%d %H:%M', time.gmtime(p['pairCreatedAt']/1000+3600))}")
else: print("no live pair")
db = sqlite3.connect("tokens.db")
for tb, cols, tc in (("watch_alerts", "sent_at,fdv,reason", "sent_at"), ("candidates", "first_seen,fdv0,liq0,age_h,h1,reason", "first_seen"), ("shadow", "first_seen,fdv,liq,score,risk,reason", "first_seen")):
    try:
        for r in db.execute(f"select {cols} from {tb} where chain='eth' and pool=? order by {tc}", (POOL,)):
            print(tb, T(r[0]), r[1:])
    except Exception as e: print(tb, "err", e)
try:
    rows = db.execute("select ts,fdv,liquidity,score,risk from momentum_log where pool=? order by ts", (POOL,)).fetchall()
    print("momentum_log rows:", len(rows))
    for r in rows[:6] + rows[-6:]: print("  ", T(r[0]), r[1:])
except Exception as e: print("momentum_log err", e)
try:
    rows = db.execute("select ts,fdv,liq,h1,buyers from eth_radar where pool=? order by ts", (POOL,)).fetchall()
    print("eth_radar rows:", len(rows), "first", T(rows[0][0]) if rows else "-")
except Exception as e: print("eth_radar err", e)
try:
    cols = [r[1] for r in db.execute("pragma table_info(alert_lag)")]
    print("alert_lag cols:", cols)
    for r in db.execute("select * from alert_lag order by rowid desc limit 6"): print("  ", [ (T(x) if isinstance(x, float) and x > 1.7e9 else x) for x in r ])
except Exception as e: print("alert_lag err", e)
