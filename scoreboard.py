"""scoreboard.py: one short results summary of every alert we have sent (real chart peaks where we have them)."""
import sqlite3, time
db = sqlite3.connect("tokens.db")
now = time.time()
def _report_start():
    """Dec 18: reports and the page count only things from page_start.txt on; the database keeps all history."""
    try:
        return float(open("page_start.txt").read().strip())
    except Exception:
        return 0.0

START = _report_start()

try: db.execute("SELECT 1 FROM alert_peaks LIMIT 1"); has_peaks = True
except Exception: has_peaks = False
rows = db.execute("SELECT chain,pool,symbol,sent_at,price_usd FROM momentum_alerts WHERE price_usd>0 AND sent_at>=? ORDER BY sent_at", (START,)).fetchall()
def stats(since, label):
    n = peak15 = peak2 = up = dead = 0
    for ch, pool, sym, sent, p0 in rows:
        if sent < since or now - sent < 3 * 3600: continue      # give each alert 3 hours before it counts
        ps = db.execute("SELECT price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)).fetchall()
        if not ps: continue
        import cleanprices   # Dec 25: ignore bad price ticks at collapsing liquidity
        cl = cleanprices.clean_series([(i, p[0], p[1]) for i, p in enumerate(ps)], p0)
        ch_high = None
        if has_peaks:
            r = db.execute("SELECT high FROM alert_peaks WHERE chain=? AND pool=?", (ch, pool)).fetchone()
            if r and r[0]: ch_high = r[0]
        hi = cleanprices.best_peak(cl, p0, ch_high)
        last, liq = ps[-1]
        n += 1
        peak15 += hi / p0 >= 1.5
        peak2 += hi / p0 >= 2
        x = (last or 0) / p0
        up += x >= 1
        dead += (x < 0.3 or (liq is not None and liq < 3000))
    if not n: return label + ": no settled alerts yet"
    pct = lambda k: f"{100 * k // n}%"
    return f"{label}: {n} alerts | peaked at 1.5x: {peak15} ({pct(peak15)}) | peaked at 2x: {peak2} ({pct(peak2)}) | last price above alert: {up} ({pct(up)}) | dead: {dead} ({pct(dead)})"
def paper(since, label, tp=1.5, sl=0.30):
    """Approximate paper result of 'sell at 1.5x, stop at -30%', from our saved price checks (no fees, no slippage, entry at alert price)."""
    tot = n = wins = 0
    for ch, pool, sym, sent, p0 in rows:
        if sent < since or now - sent < 3 * 3600: continue
        ps = db.execute("SELECT price_usd, liquidity FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)).fetchall()
        if not ps: continue
        hi = None
        if has_peaks:
            r = db.execute("SELECT high FROM alert_peaks WHERE chain=? AND pool=?", (ch, pool)).fetchone()
            hi = r[0] if r and r[0] else None
        out = None
        for price, liq in ps:
            x = 0.0 if (price is None or price <= 1e-12 or (liq is not None and liq < 100)) else price / p0
            if x <= 1 - sl: out = 1 - sl; break
            if x >= tp: out = tp; break
        if out is None and hi and hi / p0 >= tp: out = tp          # peaked at the target and never touched the stop in our checks
        if out is None:
            price, liq = ps[-1]
            out = 0.0 if (price is None or price <= 1e-12 or (liq is not None and liq < 100)) else price / p0
        n += 1; tot += out; wins += (out >= tp)
    return f"{label}: {n} alerts | avg {tot / n:.2f}x | hit target {wins}" if n else label + ": none yet"
print("SCOREBOARD (alerts older than 3h)")
print(stats(now - 86400, "last 24h"))
print(stats(now - 7 * 86400, "last 7 days"))
print(stats(0, "all time"))
print("(peaks only, not profit. The PAPER number below is the honest one)")
print("PAPER TEST: sell at 1.5x or stop at -30% (1.00x = break even, approx, no fees)")
print(paper(now - 86400, "last 24h"))
print(paper(now - 7 * 86400, "last 7 days"))

def watch_paper():
    """Paper result of the HIGH RISK WATCH messages: sell at 1.5x or stop at -30%, from saved price checks (no fees)."""
    try:
        rows_w = db.execute("SELECT chain,pool,symbol,reason,sent_at,price_usd FROM watch_alerts WHERE price_usd>0 AND sent_at>=?", (START,)).fetchall()
    except Exception:
        return "HIGH RISK WATCH: none sent yet"
    tot = n = wins = 0
    lanes = {}
    for ch, pool, sym, reason, sent, p0 in rows_w:
        if now - sent < 3 * 3600: continue
        ps = db.execute("SELECT price_usd, liquidity FROM shadow_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, sent)).fetchall()
        if not ps: continue
        out = None
        for price, liq in ps:
            x = 0.0 if (price is None or price <= 1e-12 or (liq is not None and liq < 100)) else price / p0
            if x <= 0.7: out = 0.7; break
            if x >= 1.5: out = 1.5; break
        if out is None:
            price, liq = ps[-1]
            out = 0.0 if (price is None or price <= 1e-12 or (liq is not None and liq < 100)) else price / p0
        n += 1; tot += out; wins += (out >= 1.5)
        lk = reason.split(": ", 1)[0] if reason and ": " in reason and (reason.split(": ", 1)[0] == "EARLY RUNNER" or reason.split(": ", 1)[0].startswith("YOUNG ")) else None
        if lk:
            lanes.setdefault(lk, []).append(out)
    sent_total = len(rows_w)
    lane_txt = "".join(f" | {k.lower()}: {len(v)} settled, avg {sum(v)/len(v):.2f}x" for k, v in lanes.items())
    return f"HIGH RISK WATCH: {sent_total} sent, {n} settled | paper avg {tot / n:.2f}x | hit target {wins}{lane_txt}" if n else f"HIGH RISK WATCH: {sent_total} sent, none settled yet"
print(watch_paper())
