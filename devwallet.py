"""devwallet.py SYMBOL: who launched this coin, and what has that wallet done lately? (public on-chain data)"""
import sqlite3, sys, time, requests
import creator as C
sym = sys.argv[1]
db = sqlite3.connect("tokens.db")
r = db.execute("SELECT token, chain, sent_at FROM momentum_alerts WHERE UPPER(symbol)=UPPER(?) ORDER BY sent_at DESC LIMIT 1", (sym,)).fetchone()
if not r:
    raise SystemExit("coin not found in alerts")
mint, chain, sent = r
print("coin", sym, "chain", chain, "mint", mint)
info = C.inspect(mint)
for k, v in info.items():
    print(f"  {k}: {v}")
w = info.get("creator")
if not w:
    raise SystemExit("creator wallet not found")
print("\nwallet:", w)
bal = C.rpc("getBalance", [w])
print("SOL balance:", round((bal or {}).get("value", 0) / 1e9, 3))
tx = requests.get(f"{C.API_URL}/addresses/{w}/transactions", params={"api-key": C.API_KEY, "limit": 40}, timeout=30).json()
print("recent transactions (newest first):", len(tx) if isinstance(tx, list) else tx)
for t in (tx if isinstance(tx, list) else [])[:40]:
    ts = time.strftime("%d %H:%M", time.gmtime(t.get("timestamp", 0) + 3600))
    d = (t.get("description") or "")[:110]
    print(f"  {ts} local | {t.get('source')}/{t.get('type')} | {d}")
