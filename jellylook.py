"""jellylook.py (read-only): when did the scanner first see / scan / alert coins named JELLY*, plus live data."""
import sqlite3, time, requests
T = lambda t: time.strftime("%d %b %H:%M", time.gmtime(t + 3600)) + " Lagos"
db = sqlite3.connect("tokens.db"); pools = set()
def q(tb, sql):
    try: return db.execute(sql).fetchall()
    except Exception as e: print(tb, "err", str(e)[:60]); return []
for r in q("candidates", "select chain,pool,symbol,first_seen,reason,age_h,fdv0,liq0,passed_at from candidates where upper(symbol) like '%JELLY%' order by first_seen"):
    pools.add((r[0], r[1])); print(f"FIRST SCANNED (candidates): {r[2]} {r[0]} pool {r[1][:10]} at {T(r[3])} | coin age then {r[5]:.1f}h | mcap ${r[6] or 0:,.0f} liq ${r[7] or 0:,.0f} | first result: {r[4]}" + (f" | passed at {T(r[8])}" if r[8] else ""))
for r in q("momentum_log", "select chain,pool,symbol,min(ts),max(ts),count(*) from momentum_log where upper(symbol) like '%JELLY%' group by chain,pool"):
    pools.add((r[0], r[1])); print(f"momentum_log: {r[2]} {r[0]} first logged {T(r[3])}, last {T(r[4])}, {r[5]} rows")
for r in q("alerts", "select chain,pool,symbol,sent_at,fdv,score,risk from momentum_alerts where upper(symbol) like '%JELLY%' order by sent_at"):
    pools.add((r[0], r[1])); print(f"ALERT: {r[2]} {r[0]} at {T(r[3])} mcap ${r[4]:,.0f} score {r[5]} risk {r[6]}")
for r in q("watch", "select chain,pool,symbol,sent_at,fdv,reason from watch_alerts where upper(symbol) like '%JELLY%' order by sent_at"):
    pools.add((r[0], r[1])); print(f"WATCH: {r[2]} {r[0]} at {T(r[3])} mcap ${r[4]:,.0f} | {r[5]}")
for tb in ("eth_radar", "bsc_radar", "sol_radar"):
    for r in q(tb, f"select pool,symbol,min(ts),count(*) from {tb} where upper(symbol) like '%JELLY%' group by pool"): print(f"{tb}: {r[1]} first seen by radar {T(r[2])} ({r[3]} rows)")
for ch, pool in sorted(pools):
    rows = q("candidate_prices", f"select ts,price_usd,fdv,liquidity from candidate_prices where chain='{ch}' and pool='{pool}' order by ts")
    if rows: print(f"price track {ch} {pool[:10]}: first {T(rows[0][0])} mcap ${rows[0][2] or 0:,.0f} -> last {T(rows[-1][0])} mcap ${rows[-1][2] or 0:,.0f}")
j = requests.get("https://api.dexscreener.com/latest/dex/search", params={"q": "JELLYT"}, timeout=25).json()
for p in sorted([p for p in j.get("pairs", []) if "JELLY" in p["baseToken"]["symbol"].upper()], key=lambda p: -((p.get("liquidity") or {}).get("usd") or 0))[:6]:
    c = p.get("pairCreatedAt"); print(f"LIVE {p['chainId']} {p['baseToken']['symbol']} {p['baseToken']['address']} pair created {T(c/1000) if c else '?'} | mcap ${p.get('fdv')} liq ${(p.get('liquidity') or {}).get('usd')} 1h {p['priceChange'].get('h1')}% 24h {p['priceChange'].get('h24')}%")
