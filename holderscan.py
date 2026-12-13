"""holderscan.py (read-only): top holders of every coin named CALYPSO* (any chain), via GoPlus (EVM) or Helius (Solana)."""
import sqlite3, time, requests
import holders as H
db = sqlite3.connect("tokens.db")
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
rows = db.execute("select distinct chain,pool,symbol,min(first_seen),fdv0 from candidates where upper(symbol) like 'CALYPSO%' group by chain,pool order by 4").fetchall()
print("coins named CALYPSO seen:", [(r[0], r[1][:8], r[2], T(r[3]), round(r[4] / 1e3)) for r in rows])
tok = {}
for tb in ("momentum_alerts", "watch_alerts"):
    try:
        for r in db.execute(f"select chain,pool,token from {tb} where upper(symbol) like 'CALYPSO%'"): tok[(r[0], r[1])] = r[2]
    except Exception: pass
for r in db.execute("select chain,pool,token from momentum_log where 0"): pass
for chain, pool, sym, t, fdv in rows:
    mint = tok.get((chain, pool))
    if not mint:
        try:
            d = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{ {'eth':'ethereum'}.get(chain, chain) }/{pool}", timeout=20).json()
            mint = ((d.get("pairs") or [{}])[0].get("baseToken") or {}).get("address")
        except Exception: mint = None
    print(f"\n=== {sym} {chain} pool {pool[:10]}… token {mint} first seen {T(t)} mcap ${fdv/1e3:,.0f}k")
    if not mint: print("   no token address found"); continue
    if chain == "eth":
        try:
            info = (requests.get("https://api.gopluslabs.io/api/v1/token_security/1", params={"contract_addresses": mint}, timeout=25).json().get("result") or {}).get(mint.lower()) or {}
        except Exception as e: print("   goplus failed", type(e).__name__); continue
        if not info: print("   no GoPlus data"); continue
        print(f"   holders {info.get('holder_count')} | creator {info.get('creator_address')} holds {float(info.get('creator_percent') or 0)*100:.2f}% | owner holds {float(info.get('owner_percent') or 0)*100:.2f}% | honeypot {info.get('is_honeypot')} | sell tax {info.get('sell_tax')}")
        for i, h in enumerate((info.get("holders") or [])[:10], 1):
            print(f"   {i:2}. {h.get('address')} {float(h.get('percent') or 0)*100:6.2f}% | contract {h.get('is_contract')} locked {h.get('is_locked')} tag {h.get('tag') or '-'}")
        for i, h in enumerate((info.get("lp_holders") or [])[:5], 1):
            print(f"   LP{i}. {h.get('address')} {float(h.get('percent') or 0)*100:6.2f}% locked {h.get('is_locked')} tag {h.get('tag') or '-'}")
    else:
        try:
            o = sorted(H.get_balances(mint).items(), key=lambda x: -x[1]); tot = sum(v for _, v in o)
            print(f"   {len(o)} holders")
            for i, (w, v) in enumerate(o[:10], 1): print(f"   {i:2}. {w} {v/tot*100:6.2f}%")
        except Exception as e: print("   helius failed", type(e).__name__)
