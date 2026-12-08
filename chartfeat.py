"""chartfeat.py: what did the chart look like in the 3 hours BEFORE each alert, vs how the coin ended? (5-minute candles, last ~48h of alerts)"""
import sqlite3, time, requests, statistics as st
db = sqlite3.connect("tokens.db")
H = {"Accept": "application/json;version=20230302"}
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
out = []
alerts = db.execute("SELECT chain,pool,symbol,sent_at,price_usd FROM momentum_alerts WHERE price_usd>0 AND sent_at>? ORDER BY sent_at", (time.time()-46*3600,)).fetchall()
for ch, pool, sym, sent, p0 in alerts:
    ap = db.execute("SELECT price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts DESC LIMIT 1", (ch, pool, sent)).fetchone()
    if not ap: continue
    final = 0.0 if (ap[0] is None or ap[0] <= 1e-12 or (ap[1] is not None and ap[1] < 100)) else ap[0]/p0
    time.sleep(8)
    r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/pools/{pool}/ohlcv/minute?aggregate=5&limit=576", headers=H, timeout=25)
    if r.status_code != 200:
        print(sym, "chart status", r.status_code); continue
    cs = sorted(r.json()["data"]["attributes"]["ohlcv_list"])
    pre = [c for c in cs if sent - 3*3600 <= c[0] < sent]       # ts, o, h, l, c, v
    if len(pre) < 6:
        print(sym, "too few candles before the alert (%d), coin is younger than 30 min of chart" % len(pre)); continue
    hi = max(c[2] for c in pre); lo = min(c[3] for c in pre)
    last = pre[-1][4]
    pos = (last - lo) / (hi - lo) if hi > lo else 1.0           # 1.0 = at the top of the 3h range
    up = sum(1 for c in pre if c[4] >= c[1]) / len(pre)
    vols = [c[5] for c in pre]
    big = max(vols) / sum(vols) if sum(vols) else 0
    sizes = [abs(c[4]-c[1]) / c[1] for c in pre if c[1]]
    cv = (st.pstdev(sizes) / st.mean(sizes)) if sizes and st.mean(sizes) else 0
    gain = last / pre[0][1] - 1
    out.append((sym, sent, len(pre), pos, up, big, cv, gain, final))
print("sym         alerted     candles  at-top-of-3h  up-candles  biggest-vol-share  uniformity  3h-gain   final")
for sym, sent, n, pos, up, big, cv, gain, fin in out:
    print(f"{sym[:10]:10} {T(sent)}  {n:6d}   {pos:9.2f}   {up:9.0%}   {big:12.0%}   {cv:9.2f}  {gain:+7.0%}  {fin:5.2f}x")
