"""flagcheck.py (read-only): for every ETH/BSC alert and watch (all history), GoPlus creator-power flags vs how the coin did."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db"); now = time.time()
DEX = {"eth": "ethereum", "bsc": "bsc"}; CID = {"eth": 1, "bsc": 56}
rows = []
for ch, pool, sym, sent, p0 in db.execute("select chain,pool,symbol,sent_at,price_usd from momentum_alerts where chain in ('eth','bsc') and price_usd>0 and sent_at<?", (now - 3*3600,)):
    ps = [p for p in db.execute("select price_usd,liquidity from alert_prices where chain=? and pool=? and ts>=?", (ch, pool, sent)) if p[0] and (p[1] or 0) >= 3000]
    last = db.execute("select liquidity from alert_prices where chain=? and pool=? order by ts desc limit 1", (ch, pool)).fetchone()
    rows.append(["alert", ch, pool, sym, max([p[0] for p in ps], default=0)/p0, (last[0] if last and last[0] is not None else 0) < 1000])
for ch, pool, sym, sent, p0 in db.execute("select chain,pool,symbol,sent_at,price_usd from watch_alerts where chain in ('eth','bsc') and price_usd>0 and sent_at<?", (now - 3*3600,)):
    ps = [p for p in db.execute("select price_usd,liquidity from shadow_prices where chain=? and pool=? and ts>=?", (ch, pool, sent)) if p[0] and (p[1] or 0) >= 3000]
    rows.append(["watch", ch, pool, sym, max([p[0] for p in ps], default=0)/p0, False])
print("rows:", len(rows)); FL = ["is_mintable","owner_change_balance","hidden_owner","can_take_back_ownership","transfer_pausable","is_blacklisted","is_proxy","external_call","slippage_modifiable","trading_cooldown","is_open_source"]
out = []
for kind, ch, pool, sym, best, dead in rows:
    try:
        d = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{DEX[ch]}/{pool}", timeout=20).json()
        p = (d.get("pairs") or [None])[0]; tok = p["baseToken"]["address"] if p else None
    except Exception: tok = None
    r = {}
    if tok:
        time.sleep(0.5)
        try: r = (requests.get(f"https://api.gopluslabs.io/api/v1/token_security/{CID[ch]}", params={"contract_addresses": tok}, timeout=25).json().get("result") or {}).get(tok.lower()) or {}
        except Exception: r = {}
    out.append((kind, ch, sym, best, dead, r))
known = [o for o in out if o[5]]
print("with GoPlus data:", len(known), "| no data:", len(out) - len(known))
def line(name, grp):
    n = len(grp)
    if not n: print(f"  {name:34} n=0"); return
    print(f"  {name:34} n={n:3d} | 1.5x {100*sum(g[3]>=1.5 for g in grp)//n:3d}% | 2x {100*sum(g[3]>=2 for g in grp)//n:3d}% | dead {100*sum(g[4] for g in grp)//n:3d}% | avg best {sum(g[3] for g in grp)/n:.2f}x")
for scope in ("all", "alert", "watch"):
    s = [o for o in known if scope == "all" or o[0] == scope]
    print(f"\n== {scope}"); line("everything", s)
    for f in FL:
        line(f"{f}=1", [o for o in s if str(o[5].get(f)) == "1"])
    line("ANY power flag (mint/hidden/takeback/pause/blacklist/slippage/external)", [o for o in s if any(str(o[5].get(f)) == "1" for f in ("is_mintable","hidden_owner","can_take_back_ownership","transfer_pausable","is_blacklisted","slippage_modifiable","external_call"))])
    line("NO power flag", [o for o in s if not any(str(o[5].get(f)) == "1" for f in ("is_mintable","hidden_owner","can_take_back_ownership","transfer_pausable","is_blacklisted","slippage_modifiable","external_call"))])
print("\nrecent alerts:")
for kind, ch, sym, best, dead, r in out:
    if kind == "alert": print(f"  {ch} {sym:10} best {best:.2f}x dead {int(dead)} | " + (" ".join(f"{f[:8]}={r.get(f)}" for f in FL[:7]) if r else "no data"))
