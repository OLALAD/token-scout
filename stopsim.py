"""stopsim.py (read-only): PAPER test of take-profit + stop-loss on every alert, using the real chart. No fees. Pessimistic order inside a candle: if a candle touches both the stop and the target, the stop is assumed to hit first."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
now = time.time()
GT = {"solana": "solana", "eth": "eth", "ethereum": "eth", "bsc": "bsc", "base": "base"}
H = {"Accept": "application/json;version=20230302"}
data = []
for ch, pool, sym, sent, p0 in db.execute("SELECT chain,pool,symbol,sent_at,price_usd FROM momentum_alerts WHERE price_usd>0 AND sent_at>? ORDER BY sent_at", (now-6*86400,)):
    if now - sent < 2*3600: continue
    agg = 5 if now - sent < 44*3600 else 15
    cs = []
    for attempt in range(3):
        time.sleep(8)
        try:
            r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{GT.get(ch, ch)}/pools/{pool}/ohlcv/minute?aggregate={agg}&limit=576", headers=H, timeout=25)
            if r.status_code == 200:
                cs = sorted(c for c in r.json()["data"]["attributes"]["ohlcv_list"] if c[0] >= sent - agg*60)
                break
        except Exception: pass
        time.sleep(10)
    if cs: data.append((sym, sent, p0, agg, cs))
    print("fetched", sym, agg, len(cs), flush=True)

def sim(cs, entry, tp, sl, mode):
    """candle = (ts,o,h,l,c,v). Returns the multiple of entry. mode 'stop' = stop fills at the stop price; 'gap' = fills at that candle's close (worse)."""
    for c in cs:
        lo, hi = c[3] / entry, c[2] / entry
        if lo <= 1 - sl:
            return (1 - sl) if mode == "stop" else min(1 - sl, c[4] / entry)
        if hi >= tp:
            return tp
    return cs[-1][4] / entry if cs else 0.0

def run(label, rows, delay):
    print("\n" + label)
    print("take-profit stop-loss | avg multiple if stop fills at stop price | if it fills at candle close (gap) | wins")
    for tp in (1.3, 1.5, 2.0):
        for sl in (0.2, 0.3, 0.4):
            a = b = w = 0; n = 0
            for sym, sent, p0, agg, cs in rows:
                if delay:
                    after = [c for c in cs if c[0] >= sent + 180]
                    if not after: continue
                    entry, path = after[0][1], after
                else:
                    entry, path = p0, [c for c in cs if c[0] + agg * 60 > sent]
                if entry <= 0 or not path: continue
                x = sim(path, entry, tp, sl, "stop"); y = sim(path, entry, tp, sl, "gap")
                a += x; b += y; w += (x >= tp); n += 1
            if n: print(f"  TP {tp:.1f}x  SL -{int(sl*100)}% | {a/n:.2f}x | {b/n:.2f}x | {w}/{n} hit target")

run("A) all alerts, entry at the alert price (older alerts use 15-min candles = rough)", data, False)
recent = [d for d in data if d[3] == 5]
run(f"B) recent alerts only ({len(recent)} coins, 5-min candles), entry 3 minutes AFTER the alert (realistic delay)", recent, True)
