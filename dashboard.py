import html
import sqlite3
import time

DB_FILE = "tokens.db"
OUT_FILE = "dashboard.html"
EVERY = 60

db = sqlite3.connect(DB_FILE, timeout=30)


def q(sql, params=()):
    try:
        return db.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []


def esc(x):
    return html.escape(str(x))


def money(x):
    return "-" if not x else f"${x:,.0f}"


def ago(ts):
    if not ts:
        return "never"
    s = max(0, time.time() - ts)
    if s < 90:
        return f"{int(s)}s ago"
    if s < 5400:
        return f"{int(s / 60)} min ago"
    if s < 172800:
        return f"{s / 3600:.1f} h ago"
    return f"{s / 86400:.1f} days ago"


def change_cell(c):
    if c is None:
        return '<td class="num muted">-</td>'
    cls = "up" if c > 0 else "down" if c < 0 else "muted"
    return f'<td class="num {cls}">{c:+.0f}%</td>'


def spark(points, entry):
    if len(points) < 2:
        return ""
    w, h = 120, 28
    lo, hi = min(points), max(points)
    span = (hi - lo) or 1
    xs = [i * (w - 2) / (len(points) - 1) + 1 for i in range(len(points))]
    ys = [h - 2 - (p - lo) / span * (h - 4) for p in points]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    color = "#1a7f4b" if points[-1] >= entry else "#c0392b"
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<polyline fill="none" stroke="{color}" stroke-width="1.5" points="{path}"/></svg>')


def alert_rows():
    rows = q("SELECT chain, pool, symbol, sent_at, score, risk, price_usd, fdv "
             "FROM momentum_alerts ORDER BY sent_at DESC LIMIT 40")
    out = []
    for chain, pool, symbol, sent_at, score, risk, entry, fdv in rows:
        prices = q("SELECT ts, price_usd FROM alert_prices WHERE chain = ? AND pool = ? "
                   "AND ts >= ? ORDER BY ts", (chain, pool, sent_at))
        series = [p for _, p in prices if p]
        latest = (series[-1] / entry - 1) * 100 if series and entry else None
        best = (max(series) / entry - 1) * 100 if series and entry else None
        worst = (min(series) / entry - 1) * 100 if series and entry else None
        out.append(
            f"<tr><td><b><a href=coin_{chain}_{pool[:10]}.html>{esc(symbol)}</a></b></td><td>{esc(chain)}</td>"
            f"<td>{esc(time.strftime('%m-%d %H:%M', time.localtime(sent_at)))}</td>"
            f'<td class="num">{money(fdv)}</td>'
            f'<td class="num">{score:.0f}</td><td class="num">{risk:.0f}</td>'
            f"{change_cell(latest)}{change_cell(best)}{change_cell(worst)}"
            f"<td>{spark(series, entry) if entry else ''}</td></tr>")
    return "".join(out) or '<tr><td colspan="10" class="muted">No alerts yet.</td></tr>'


def candidate_rows():
    last = q("SELECT MAX(ts) FROM momentum_log")
    if not last or not last[0][0]:
        return '<tr><td colspan="6" class="muted">No scan data yet.</td></tr>', None
    t = last[0][0]
    rows = q("SELECT symbol, chain, score, risk, fdv, liquidity FROM momentum_log "
             "WHERE ts >= ? ORDER BY score DESC LIMIT 15", (t - 400,))
    out = "".join(
        f"<tr><td><b>{esc(s)}</b></td><td>{esc(c)}</td>"
        f'<td class="num">{sc:.0f}</td><td class="num">{rk:.0f}</td>'
        f'<td class="num">{money(f)}</td><td class="num">{money(l)}</td></tr>'
        for s, c, sc, rk, f, l in rows)
    return out or '<tr><td colspan="6" class="muted">Nothing passed the filters.</td></tr>', t


def build():
    n_alerts = (q("SELECT COUNT(*) FROM momentum_alerts") or [(0,)])[0][0]
    n_today = (q("SELECT COUNT(*) FROM momentum_alerts WHERE sent_at > ?",
                 (time.time() - 86400,)) or [(0,)])[0][0]
    last_price = (q("SELECT MAX(ts) FROM alert_prices") or [(None,)])[0][0]
    cand_html, last_scan = candidate_rows()
    scan_state = "ok" if last_scan and time.time() - last_scan < 900 else "stale"
    price_state = "ok" if last_price and time.time() - last_price < 1500 else "stale"

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta http-equiv="refresh" content="{EVERY}">
<title>Token Scout</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#1c1e21;background:#fafafa}}
h1{{font-size:20px;margin:0 0 4px}} h2{{font-size:15px;margin:28px 0 8px}}
.sub{{color:#666;font-size:13px}}
.tiles{{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}}
.tile{{background:#fff;border:1px solid #e3e3e3;border-radius:8px;padding:10px 16px;min-width:140px}}
.tile .v{{font-size:22px;font-weight:600}} .tile .l{{font-size:12px;color:#666}}
table{{border-collapse:collapse;background:#fff;border:1px solid #e3e3e3;border-radius:8px;font-size:13px}}
th,td{{padding:6px 12px;text-align:left;border-bottom:1px solid #eee}}
th{{font-size:12px;color:#666;font-weight:600}}
.num{{text-align:right;font-variant-numeric:tabular-nums}}
.up{{color:#1a7f4b}} .down{{color:#c0392b}} .muted{{color:#999}}
.ok{{color:#1a7f4b}} .stale{{color:#c0392b}}
.note{{font-size:12px;color:#666;margin-top:24px;max-width:760px}}
</style></head><body>
<h1>Token Scout</h1>
<div class="sub">Updated {esc(time.strftime('%Y-%m-%d %H:%M:%S'))} &middot; refreshes every {EVERY}s</div>
<div class="tiles">
<div class="tile"><div class="v">{n_alerts}</div><div class="l">alerts, all time</div></div>
<div class="tile"><div class="v">{n_today}</div><div class="l">alerts, last 24 h</div></div>
<div class="tile"><div class="v {scan_state}">{esc(ago(last_scan))}</div><div class="l">last scanner activity</div></div>
<div class="tile"><div class="v {price_state}">{esc(ago(last_price))}</div><div class="l">last price check</div></div>
</div>
<h2>Alerts (newest first)</h2>
<table><tr><th>Token</th><th>Chain</th><th>Alerted</th><th class="num">Mcap then</th>
<th class="num">Score</th><th class="num">Risk</th><th class="num">Now</th>
<th class="num">Best</th><th class="num">Worst</th><th>Price path</th></tr>
{alert_rows()}</table>
<h2>Top candidates in the latest scan</h2>
<table><tr><th>Token</th><th>Chain</th><th class="num">Score</th><th class="num">Risk</th>
<th class="num">Mcap</th><th class="num">Liquidity</th></tr>{cand_html}</table>
<div class="note">Red timestamps mean that script is not running. "Now/Best/Worst" are price
changes since the alert, based on the checks the follower recorded. A few alerts prove
nothing. This is a research tool, not financial advice.</div>
</body></html>"""


print("Dashboard running. Open dashboard.html in your browser. CTRL + C to stop.")
try:
    while True:
        with open(OUT_FILE, "w", encoding="utf-8") as f:
            f.write(build())
        print(time.strftime("%H:%M:%S"), "dashboard updated")
        time.sleep(EVERY)
except KeyboardInterrupt:
    print("\nStopped.")
