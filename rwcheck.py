"""rwcheck.py MINT: run the repeat-wallet check on a coin (any pool we have recorded for it)."""
import sqlite3, sys, requests, time
from ringcheck import repeat_wallets, fetch_trades, busy_wallets
mint = sys.argv[1]
db = sqlite3.connect("tokens.db")
pool = None
for t in ("shadow", "momentum_alerts", "candidates"):
    try:
        col = "token" if t == "momentum_alerts" else None
        r = db.execute("SELECT chain, pool FROM momentum_alerts WHERE token=?", (mint,)).fetchone() if t == "momentum_alerts" else None
    except Exception:
        r = None
    if r: chain, pool = r; break
if not pool:
    H = {"Accept": "application/json;version=20230302"}
    j = requests.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{mint}/pools", headers=H, timeout=20).json()
    pools = j.get("data") or []
    if not pools: raise SystemExit("no pool found")
    pool = pools[0]["attributes"]["address"]; chain = "solana"
    time.sleep(8)
print("chain", chain, "pool", pool)
tr = fetch_trades(chain, pool)
print("trades fetched:", len(tr or []))
ws = busy_wallets(tr or [])
print("busy wallets in this pool:", len(ws))
bad = repeat_wallets(db, chain, pool)
print("repeat wallets (busy in 2+ of our faded alerts):", len(bad))
for w in bad: print("  ", w)
print("rule: 1-4 = +10 risk, 5+ = skip")
