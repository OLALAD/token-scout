"""earlycheck.py: for each recent alert, when did we first see it, why was it rejected then, and when did it really cross $100k?"""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
H = {"Accept": "application/json;version=20230302"}
T = lambda t: time.strftime("%H:%M", time.gmtime(t))
rows = db.execute("SELECT chain,pool,symbol,sent_at,price_usd,fdv FROM momentum_alerts WHERE sent_at > ? ORDER BY sent_at", (time.time() - 36*3600,)).fetchall()
for ch, pool, sym, sent, p0, fdv in rows:
    print(f"\n=== {sym} alerted {T(sent)} UTC at mcap {fdv:,.0f}")
    c = db.execute("SELECT first_seen, reason, fdv0, liq0, age_h, h1, passed_at FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    if c:
        fs, rs, f0, l0, age, h1, pa = c
        print(f"  first seen {T(fs)} mcap {f0 or 0:,.0f} liq {l0 or 0:,.0f} age {age or 0:.2f}h h1 {h1 or 0:+.0f}% first result: {rs}; passed at {T(pa) if pa else 'n/a'}")
    else:
        print("  not in candidate log")
    time.sleep(8)
    r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/pools/{pool}/ohlcv/minute?aggregate=5&limit=200", headers=H, timeout=20)
    if r.status_code != 200:
        print("  chart status", r.status_code); continue
    cs = sorted(r.json()["data"]["attributes"]["ohlcv_list"])
    if not cs or not p0: continue
    sup = fdv / p0
    first = cs[0][0]
    t100 = next((t for t, o, h, l, cl, v in cs if h * sup >= 100000), None)
    t200 = next((t for t, o, h, l, cl, v in cs if h * sup >= 200000), None)
    pk = max(cs, key=lambda x: x[2])
    print(f"  chart starts {T(first)} (about when pool began); crossed $100k at {T(t100) if t100 else 'never in chart'}, $200k at {T(t200) if t200 else 'never'}, peak {pk[2]*sup:,.0f} at {T(pk[0])}")
    if t100: print(f"  alert came {(sent - t100)/60:.0f} min after it first crossed $100k")
