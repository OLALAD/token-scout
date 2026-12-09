"""profitreview.py (read-only): PAPER test. For each alert: how fast did it reach 1.5x / 2x on the real chart, and what would a fixed take-profit have returned vs holding? No fees, no slippage, entry assumed at the alert price."""
import sqlite3, time, requests, statistics as st
db = sqlite3.connect("tokens.db")
now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
GT = {"solana": "solana", "eth": "eth", "ethereum": "eth", "bsc": "bsc", "base": "base"}
H = {"Accept": "application/json;version=20230302"}
rows = []
for ch, pool, sym, sent, p0 in db.execute("SELECT chain,pool,symbol,sent_at,price_usd FROM momentum_alerts WHERE price_usd>0 AND sent_at>? ORDER BY sent_at", (now-6*86400,)):
    ap = db.execute("SELECT price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)).fetchall()
    if not ap or now - sent < 2*3600: continue
    last, lq = ap[-1]
    final = 0.0 if (last is None or last <= 1e-12 or (lq is not None and lq < 100)) else last / p0
    c = db.execute("SELECT first_seen, age_h, h24 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    age = (c[1] + (sent - c[0]) / 3600) if c and c[1] is not None else None
    agg = 5 if now - sent < 44*3600 else 15
    cs = []
    for attempt in range(3):
        time.sleep(8)
        try:
            r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{GT.get(ch, ch)}/pools/{pool}/ohlcv/minute?aggregate={agg}&limit=576", headers=H, timeout=25)
            if r.status_code == 200:
                cs = sorted(c2 for c2 in r.json()["data"]["attributes"]["ohlcv_list"] if c2[0] >= sent)
                break
        except Exception: pass
        time.sleep(10)
    def tt(mult):
        for c2 in cs:
            if c2[2] >= p0 * mult: return max(0, (c2[0] - sent) / 60)
        return None
    t15, t2 = tt(1.5), tt(2.0)
    peak = max([c2[2] / p0 for c2 in cs] + [1.0]) if cs else None
    rows.append(dict(sym=sym, sent=sent, age=age, h24=c[2] if c else None, final=final, t15=t15, t2=t2, peak=peak, res=agg))
    print(f"{T(sent)} {sym[:10]:10} age {('n/a' if age is None else f'{age:6.1f}h'):>8} h24 {('n/a' if not c or c[2] is None else f'{c[2]:.0f}%'):>7} | peak {('n/a' if peak is None else f'{peak:.2f}x'):>6} | 1.5x after {('-' if t15 is None else f'{t15:.0f}min'):>7} 2x after {('-' if t2 is None else f'{t2:.0f}min'):>7} | last {final:.2f}x ({agg}min candles)", flush=True)
def summ(name, g):
    if not g: return
    n = len(g)
    r15 = [r for r in g if r["t15"] is not None]; r2 = [r for r in g if r["t2"] is not None]
    pnl = lambda tp, key: sum((tp if r[key] is not None else r["final"]) for r in g) / n
    hold = sum(r["final"] for r in g) / n
    med = lambda L: f"{st.median(r['t15' if L == 15 else 't2'] for r in (r15 if L == 15 else r2)):.0f}min" if (r15 if L == 15 else r2) else "-"
    print(f"{name:28} n={n:2} | reached 1.5x {len(r15):2} (median {med(15)}) | reached 2x {len(r2):2} (median {med(2)}) | paper avg multiple: sell@1.5x {pnl(1.5, 't15'):.2f}x, sell@2x {pnl(2.0, 't2'):.2f}x, hold {hold:.2f}x")
print("\n=== PAPER RESULTS (1.00x = break even; no fees, slippage or entry delay) ===")
summ("all alerts", rows)
summ("age under 2h at alert", [r for r in rows if r["age"] is not None and r["age"] < 2])
summ("age 2h and older", [r for r in rows if r["age"] is not None and r["age"] >= 2])
summ("24h change under +100%", [r for r in rows if r["h24"] is not None and r["h24"] < 100])
summ("24h change +100% or more", [r for r in rows if r["h24"] is not None and r["h24"] >= 100])
