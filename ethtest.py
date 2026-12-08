"""ethtest.py (read-only): every eth/bsc/base coin rejected as 'overextended' in the last 5 days. Would an 'EVM safe-contract exception' (LP burned/locked, no owner, no honeypot, tax<=5%, not mintable) have let in winners or rugs?"""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
M = {"eth": "ethereum", "ethereum": "ethereum", "bsc": "bsc", "base": "base"}
CID = {"eth": 1, "ethereum": 1, "bsc": 56, "base": 8453}
rows = db.execute("SELECT chain,pool,symbol,first_seen,price0,fdv0,liq0,h24 FROM candidates WHERE reason='overextended' AND chain!='solana' AND first_seen>? AND price0>0 ORDER BY first_seen", (now-5*86400,)).fetchall()
seen = set(); res = []
print(len(rows), "evm overextended rejections in 5 days")
for ch, pool, sym, t0, p0, fdv0, liq0, h24 in rows:
    if (ch, pool) in seen: continue
    seen.add((ch, pool))
    try: js = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M[ch]}/{pool}", timeout=25).json().get("pairs") or []
    except Exception: js = []
    if not js: print(f"{T(t0)} {sym[:10]:10} {ch[:3]} no live data (pair gone)"); res.append((sym, None, None, False)); continue
    p = js[0]; x = float(p.get("priceUsd") or 0) / p0; liq = (p.get("liquidity") or {}).get("usd") or 0; tok = p["baseToken"]["address"]
    safe = None; why = ""
    try:
        g = requests.get(f"https://api.gopluslabs.io/api/v1/token_security/{CID[ch]}?contract_addresses={tok}", timeout=25).json()["result"][tok.lower()]
        lp = g.get("lp_holders") or []
        lp_locked = sum(float(h.get("percent") or 0) for h in lp if h.get("is_locked") or "dead" in (h.get("tag") or "").lower() or (h.get("address") or "").lower().endswith("dead"))
        checks = {"no honeypot": g.get("is_honeypot") == "0", "tax<=5%": float(g.get("buy_tax") or 0) <= .05 and float(g.get("sell_tax") or 0) <= .05,
                  "no owner": g.get("owner_address") in (None, "", "0x0000000000000000000000000000000000000000") or g.get("can_take_back_ownership") == "0" and not g.get("owner_address"),
                  "not mintable": g.get("is_mintable") == "0", "LP>=90% locked/burned": lp_locked >= 0.9}
        safe = all(checks.values()); why = ",".join(k for k, v in checks.items() if not v)
    except Exception as e: why = "GoPlus failed " + type(e).__name__
    time.sleep(1.2)
    dead = x < 0.3 or liq < 3000
    res.append((sym, x, liq, safe))
    print(f"{T(t0)} {sym[:10]:10} {ch[:3]} h24 {h24:8.0f}% | now {x:6.2f}x liq {liq/1000:6.0f}k {'DEAD' if dead else ''} | safe-contract: {safe} {('(fails: ' + why + ')') if why else ''}")
ok = [r for r in res if r[3]]
print("\nwould pass the exception:", len(ok), "->", [(r[0], round(r[1], 2)) for r in ok])
print("of those still alive (liq>=10k, now>=0.5x):", sum(1 for r in ok if r[2] and r[2] >= 10000 and r[1] >= 0.5), "| dead:", sum(1 for r in ok if r[1] is not None and (r[1] < 0.3 or r[2] < 3000)))
