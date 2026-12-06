"""skipcheck.py SYMBOL: what we recorded for a skipped coin, plus its real 1-minute chart."""
import sqlite3, sys, time, requests
sym = sys.argv[1]
db = sqlite3.connect("tokens.db")
row = db.execute("SELECT chain, pool, symbol, reason, first_seen, price_usd, fdv, liq, score, risk FROM shadow WHERE lower(symbol)=lower(?) ORDER BY first_seen DESC LIMIT 1", (sym,)).fetchone()
if not row: raise SystemExit("not in skipped list")
ch, pool, s, reason, t0, p0, fdv, liq, score, risk = row
print(f"{s} {ch} skipped {time.strftime('%H:%M:%S', time.gmtime(t0))} UTC reason {reason} price {p0} mcap {fdv:.0f} liq {liq:.0f}\npool {pool}")
c = db.execute("SELECT age_h, h1, h6, h24, vol1, buyers1, trades1 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
print("candidate row (age_h, h1, h6, h24, vol1, buyers, trades):", c)
print("--- our recorded prices")
for ts, p, f, l in db.execute("SELECT ts, price_usd, fdv, liquidity FROM shadow_prices WHERE chain=? AND pool=? ORDER BY ts", (ch, pool)):
    print(f"  {time.strftime('%H:%M:%S', time.gmtime(ts))} price {p} mcap {f or 0:.0f} liq {l or 0:.0f} ({(p/p0-1)*100 if p0 and p else 0:+.0f}%)")
H = {"Accept": "application/json;version=20230302"}
r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/pools/{pool}", headers=H, timeout=20)
if r.status_code == 200:
    a = r.json()["data"]["attributes"]
    print("--- GeckoTerminal now: created", a.get("pool_created_at"), "price", a.get("base_token_price_usd"), "fdv", a.get("fdv_usd"), "liq", a.get("reserve_in_usd"), "change", a.get("price_change_percentage"))
time.sleep(8)
r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/pools/{pool}/ohlcv/minute?aggregate=5&limit=60", headers=H, timeout=20)
if r.status_code == 200:
    print("--- real 5-minute candles (time UTC, open, high, low, close, volume)")
    for t, o, h, l, cl, v in sorted(r.json()["data"]["attributes"]["ohlcv_list"]):
        print(f"  {time.strftime('%H:%M', time.gmtime(t))} o {o:.3e} h {h:.3e} l {l:.3e} c {cl:.3e} vol {v:.0f}")
else:
    print("ohlcv status", r.status_code)
