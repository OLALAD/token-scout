import base64
import html
import os
import re
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv(".env")

APP_NAME = "Token Scout"
DB_FILE = "tokens.db"
PORT = int(os.getenv("WEB_PORT", "8000"))
HOST = os.getenv("WEB_HOST", "127.0.0.1")
PASSWORD = os.getenv("WEB_PASSWORD", "")
REFRESH = 60
LOW_CAP = 100_000

DEX_SLUG = {"solana": "solana", "eth": "ethereum", "base": "base", "bsc": "bsc"}
CHAIN_LABEL = {"solana": "Solana", "eth": "Ethereum", "base": "Base", "bsc": "BNB Chain"}
EXPLORERS = {
    "solana": "https://solscan.io/account/",
    "eth": "https://etherscan.io/address/",
    "base": "https://basescan.org/address/",
    "bsc": "https://bscscan.com/address/",
}


def connect():
    return sqlite3.connect(f"file:{DB_FILE}?mode=ro", uri=True, timeout=30)


def chart_peak(db, chain, pool):
    """Highest real chart price since the alert (list of 0 or 1 values). Safe if the table does not exist yet."""
    try:
        r = db.execute("SELECT high FROM alert_peaks WHERE chain = ? AND pool = ?", (chain, pool)).fetchone()
        return [r[0]] if r and r[0] else []
    except Exception:
        return []


def _page_start():
    try:
        return float(open("page_start.txt").read().strip())
    except Exception:
        return 0.0


PAGE_START = _page_start()      # the page shows only alerts sent after this moment


def q(db, sql, params=()):
    try:
        return db.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []


def esc(x):
    return html.escape(str(x))


def money(x):
    return "-" if not x else f"${x:,.0f}"


def price_fmt(p):
    if not p:
        return "-"
    return f"${p:,.4f}" if p >= 1 else f"${p:.10f}".rstrip("0")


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


def when(ts):
    return time.strftime("%d %b %H:%M", time.localtime(ts))


def pct(new, old):
    return (new / old - 1) * 100 if old and new else None


def pct_html(c, big=False):
    if c is None:
        return '<span class="muted">-</span>'
    cls = "up" if c > 0 else "down" if c < 0 else "muted"
    return f'<span class="{cls}">{c:+.0f}%</span>'


def xmult(c):
    if c is None:
        return '<span class="muted">-</span>'
    m = 1 + c / 100
    cls = "up" if m >= 1.05 else "muted"
    return f'<b class="{cls}">{m:.2f}x</b>' if m < 10 else f'<b class="{cls}">{m:.1f}x</b>'


def short(s, n=6):
    return s if len(s) <= 2 * n + 1 else s[:n] + "..." + s[-n:]


CSS = """
:root{--bg:#f6f7f9;--card:#fff;--line:#e3e5e8;--text:#1c1e21;--muted:#7a7f87;--up:#1a7f4b;--down:#c0392b;--accent:#1a56db}
@media (prefers-color-scheme: dark){:root{--bg:#14161a;--card:#1d2026;--line:#2c3038;--text:#e8eaed;--muted:#8d939c;--up:#3ecf8e;--down:#ff6b5e;--accent:#6ea0ff}}
*{box-sizing:border-box}
body{font-family:system-ui,Segoe UI,Arial,sans-serif;margin:0;background:var(--bg);color:var(--text)}
.wrap{max-width:980px;margin:0 auto;padding:16px}
h1{font-size:22px;margin:0}h2{font-size:15px;margin:26px 0 8px}
a{color:var(--accent);text-decoration:none}
.sub{color:var(--muted);font-size:13px;margin-top:4px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:16px 0}
.tile,.card,.box{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px}
.tile .v{font-size:20px;font-weight:600}.tile .l{font-size:12px;color:var(--muted)}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:12px}
.card{display:block;color:inherit}
.card .top{display:flex;justify-content:space-between;align-items:center}
.card .name{font-size:17px;font-weight:600}
.row{display:flex;justify-content:space-between;font-size:13px;margin-top:6px}
.row span:first-child{color:var(--muted)}
.chip{font-size:11px;padding:2px 7px;border-radius:99px;border:1px solid var(--line);margin-left:6px}
.chip.low{color:var(--accent);border-color:var(--accent)}.chip.warn{color:var(--down);border-color:var(--down)}
.up{color:var(--up)}.down{color:var(--down)}.muted{color:var(--muted)}
.ok{color:var(--up)}.stale{color:var(--down)}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:5px 8px;text-align:left;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:600;font-size:12px}.num{text-align:right}
.scroll{max-height:380px;overflow:auto}
iframe{width:100%;height:620px;border:1px solid var(--line);border-radius:10px;background:var(--card)}
.note{font-size:12px;color:var(--muted);margin-top:24px}
.btn{width:100%;padding:14px;font-size:15px;border:1px solid var(--accent);color:var(--accent);background:var(--card);border-radius:10px}
"""


def page(title, body, refresh=0):
    meta = f'<meta http-equiv="refresh" content="{refresh}">' if refresh else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#1a56db">{meta}
<title>{esc(title)}</title><style>{CSS}</style></head>
<body><div class="wrap">{body}</div></body></html>"""


def home():
    db = connect()
    alerts = q(db, "SELECT chain, pool, symbol, sent_at, score, risk, price_usd, fdv "
                   "FROM momentum_alerts WHERE sent_at >= ? ORDER BY sent_at DESC LIMIT 100", (PAGE_START,))
    n_all = len(q(db, "SELECT 1 FROM momentum_alerts WHERE sent_at >= ?", (PAGE_START,)))
    n_day = len(q(db, "SELECT 1 FROM momentum_alerts WHERE sent_at > ?", (max(time.time() - 86400, PAGE_START),)))
    last_scan = (q(db, "SELECT MAX(ts) FROM momentum_log") or [(None,)])[0][0]
    last_price = (q(db, "SELECT MAX(ts) FROM alert_prices") or [(None,)])[0][0]
    scan_cls = "ok" if last_scan and time.time() - last_scan < 3600 else "stale"
    price_cls = "ok" if last_price and time.time() - last_price < 1500 else "stale"

    cards = []
    for chain, pool, symbol, sent_at, score, risk, entry, fdv in alerts:
        rows = q(db, "SELECT ts, price_usd, fdv FROM alert_prices WHERE chain = ? AND pool = ? "
                     "AND ts >= ? ORDER BY ts", (chain, pool, sent_at))
        prices = [p for _, p, _f in rows if p]
        mcap_now = next((f for _, p, f in reversed(rows) if p and f), None)
        latest = pct(prices[-1], entry) if prices else None
        pk = chart_peak(db, chain, pool)
        best = pct(max(prices + pk), entry) if prices else None
        worst = pct(min(prices), entry) if prices else None
        warns = q(db, "SELECT kind FROM exit_warnings WHERE chain = ? AND pool = ?", (chain, pool))
        chips = ""
        if fdv and fdv <= LOW_CAP:
            chips += '<span class="chip low">LOW-CAP</span>'
        if warns:
            chips += '<span class="chip warn">EXIT WARNING</span>'
        cards.append(f"""<a class="card" href="/coin/{esc(chain)}/{esc(pool)}" data-chain="{esc(chain)}" data-pool="{esc(pool)}" data-entry="{entry or 0}" data-sent="{sent_at:.0f}" data-latest="{'' if latest is None else f'{latest:.1f}'}">
<div class="top"><span class="name">{esc(symbol)}{chips}</span><span class="live-pct">{pct_html(latest)}</span></div>
<div class="row"><span>{esc(CHAIN_LABEL.get(chain, chain))}</span><span>{esc(when(sent_at))}</span></div>
<div class="row"><span>Market cap at alert</span><span>{money(fdv)}</span></div>
<div class="row"><span>Market cap now</span><span><b class="live-mcap">{money(mcap_now)}</b></span></div>
<div class="row"><span>Peak since alert</span><span>{xmult(best)} ({pct_html(best)})</span></div>
<div class="row"><span>Worst since</span><span>{pct_html(worst)}</span></div>
<div class="row"><span>Score / risk</span><span>{score:.0f} / {risk:.0f}</span></div></a>""")
    cards_html = "".join(cards) or '<div class="box muted">No alerts yet. They appear here automatically.</div>'

    body = f"""<h1>{esc(APP_NAME)}</h1>
<div class="sub">Alerted coins, updated automatically &middot; {esc(time.strftime('%H:%M:%S'))}</div>
<div class="tiles">
<div class="tile"><div class="v">{n_all}</div><div class="l">alerts, all time</div></div>
<div class="tile"><div class="v">{n_day}</div><div class="l">alerts, last 24 h</div></div>
<div class="tile"><div class="v {scan_cls}">{esc(ago(last_scan))}</div><div class="l">last candidate scan</div></div>
<div class="tile"><div class="v {price_cls}">{esc(ago(last_price))}</div><div class="l">last price check</div></div>
</div>
<h2>Alerted coins (newest first)</h2><div class="cards">{cards_html}</div>
<div class="note">Percentages are price changes since the alert, from the checks the follower
recorded, so a gap means the phone was asleep. Red times mean a script is not running.
Research tool only, not financial advice.</div>"""
    return page(APP_NAME, body, REFRESH)


def line_chart(entry_ts, points):
    if len(points) < 2:
        return '<div class="muted">Not enough price checks recorded yet.</div>'
    w, h, pl, pr, pt, pb = 820, 220, 52, 10, 12, 26
    ys = [p for _, p in points]
    lo, hi = min(0, min(ys)), max(0, max(ys))
    span = (hi - lo) or 1
    t0, t1 = points[0][0], points[-1][0]
    tspan = (t1 - t0) or 1

    def x(t):
        return pl + (t - t0) / tspan * (w - pl - pr)

    def y(v):
        return pt + (hi - v) / span * (h - pt - pb)

    out = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="Price change since alert">']
    for v in sorted({lo, 0, hi}):
        out.append(f'<line x1="{pl}" x2="{w - pr}" y1="{y(v):.1f}" y2="{y(v):.1f}" '
                   f'stroke="currentColor" opacity="{0.5 if v == 0 else 0.15}"/>'
                   f'<text x="{pl - 6}" y="{y(v) + 4:.1f}" font-size="11" text-anchor="end" '
                   f'fill="currentColor" opacity="0.7">{v:+.0f}%</text>')
    path = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in points)
    color = "#1a7f4b" if ys[-1] >= 0 else "#c0392b"
    out.append(f'<polyline fill="none" stroke="{color}" stroke-width="2" points="{path}"/>')
    for t, v in points:
        out.append(f'<circle cx="{x(t):.1f}" cy="{y(v):.1f}" r="2.5" fill="{color}"/>')
    for frac, anchor in ((0, "start"), (0.5, "middle"), (1, "end")):
        t = t0 + tspan * frac
        out.append(f'<text x="{pl + (w - pl - pr) * frac:.1f}" y="{h - 6}" font-size="11" '
                   f'text-anchor="{anchor}" fill="currentColor" opacity="0.7">{esc(when(t))}</text>')
    out.append("</svg>")
    return "".join(out)


def coin(chain, pool):
    if chain not in DEX_SLUG or not re.fullmatch(r"[A-Za-z0-9]{20,100}", pool):
        return None
    db = connect()
    a = q(db, "SELECT symbol, sent_at, score, risk, price_usd, fdv, token FROM momentum_alerts "
              "WHERE chain = ? AND pool = ? ORDER BY sent_at DESC LIMIT 1", (chain, pool))
    if not a:
        return None
    symbol, sent_at, score, risk, entry, fdv, token = a[0]
    rows = q(db, "SELECT ts, price_usd, fdv, liquidity FROM alert_prices WHERE chain = ? "
                 "AND pool = ? AND ts >= ? ORDER BY ts", (chain, pool, sent_at))
    prices = [(t, p) for t, p, _, _ in rows if p]
    latest = pct(prices[-1][1], entry) if prices else None
    pk = chart_peak(db, chain, pool)
    best = pct(max([p for _, p in prices] + pk), entry) if prices else None
    worst = pct(min(p for _, p in prices), entry) if prices else None
    liq_now = rows[-1][3] if rows else 0
    mcap_now = next((f for _, p, f, _l in reversed(rows) if p and f), None)
    liq_peak = max([r[3] for r in rows] or [0])
    points = [(sent_at, 0.0)] + [(t, pct(p, entry)) for t, p in prices if entry]
    chart = line_chart(sent_at, points)

    buys = q(db, "SELECT ts, wallet, usd FROM wallet_buys WHERE chain = ? AND pool = ? "
                 "ORDER BY ts DESC LIMIT 100", (chain, pool))
    totals = q(db, "SELECT COUNT(*), COUNT(DISTINCT wallet), SUM(usd) FROM wallet_buys "
                   "WHERE chain = ? AND pool = ?", (chain, pool))
    n_buys, n_wallets, usd_total = totals[0] if totals else (0, 0, 0)
    expl = EXPLORERS.get(chain, "")
    buy_rows = "".join(
        f'<tr><td>{esc(when(ts))}</td><td class="num">{money(usd)}</td>'
        f'<td><a href="{esc(expl + w)}" target="_blank" rel="noopener">{esc(short(w))}</a></td></tr>'
        for ts, w, usd in buys) or '<tr><td colspan="3" class="muted">No buys recorded yet.</td></tr>'

    log = q(db, "SELECT ts, score, risk, price_usd, fdv, liquidity FROM momentum_log "
                "WHERE chain = ? AND pool = ? ORDER BY ts DESC LIMIT 40", (chain, pool))
    log_rows = "".join(
        f'<tr><td>{esc(when(ts))}</td><td class="num">{sc:.0f}</td><td class="num">{rk:.0f}</td>'
        f'<td class="num">{esc(price_fmt(p))}</td><td class="num">{money(f)}</td>'
        f'<td class="num">{money(l)}</td></tr>'
        for ts, sc, rk, p, f, l in log) or '<tr><td colspan="6" class="muted">No scans recorded.</td></tr>'

    warns = q(db, "SELECT kind, sent_at FROM exit_warnings WHERE chain = ? AND pool = ? "
                  "ORDER BY sent_at", (chain, pool))
    names = {"drop25": "Down 25% from peak", "drop50": "Down 50% from peak",
             "liq30": "Liquidity fell 30%", "liq15": "Liquidity fell 15% (early)",
             "trail15": "Fell 15% from peak"}
    warn_html = "".join(f'<div class="down">{esc(names.get(k, k))} &middot; {esc(when(t))}</div>'
                        for k, t in warns) or '<div class="muted">No exit warnings sent.</div>'

    slug = DEX_SLUG[chain]
    embed = (f"https://dexscreener.com/{slug}/{pool}"
             "?embed=1&theme=dark&trades=1&info=0")
    body = f"""<a href="/">&larr; {esc(APP_NAME)}</a>
<div id="coinmeta" data-chain="{esc(chain)}" data-pool="{esc(pool)}" data-entry="{entry or 0}"></div>
<h1 style="margin-top:8px">{esc(symbol)} <span class="muted" style="font-size:14px">{esc(CHAIN_LABEL.get(chain, chain))}</span></h1>
<div class="sub">Alerted {esc(when(sent_at))} ({esc(ago(sent_at))}) &middot;
<a href="https://dexscreener.com/{esc(slug)}/{esc(pool)}" target="_blank" rel="noopener">DexScreener</a> &middot;
<a href="https://www.geckoterminal.com/{esc(chain)}/pools/{esc(pool)}" target="_blank" rel="noopener">GeckoTerminal</a></div>
<div class="tiles">
<div class="tile"><div class="v">{esc(price_fmt(entry))}</div><div class="l">price at alert</div></div>
<div class="tile"><div class="v live-pct">{pct_html(latest)}</div><div class="l">change since alert</div></div>
<div class="tile"><div class="v">{xmult(best)}</div><div class="l">peak since alert ({pct_html(best)})</div></div>
<div class="tile"><div class="v">{pct_html(worst)}</div><div class="l">worst recorded</div></div>
<div class="tile"><div class="v">{money(fdv)}</div><div class="l">market cap at alert</div></div>
<div class="tile"><div class="v live-mcap">{money(mcap_now)}</div><div class="l">market cap now</div></div>
<div class="tile"><div class="v">{money(liq_now)}</div><div class="l">liquidity (peak {money(liq_peak)})</div></div>
<div class="tile"><div class="v">{score:.0f} / {risk:.0f}</div><div class="l">score / risk at alert</div></div>
</div>
<h2>Price since the alert (our recorded checks)</h2><div class="box">{chart}</div>
<h2>Live chart and transactions</h2>
<button class="btn" data-src="{esc(embed)}" onclick="var f=document.createElement('iframe');f.src=this.dataset.src;f.title='Live chart and transactions';this.replaceWith(f)">Load live chart and transactions</button>
<div class="sub">Live view from DexScreener. It needs internet and may not load on some networks.</div>
<h2>Exit warnings</h2><div class="box">{warn_html}</div>
<h2>Buyers we recorded ({n_buys or 0} buys from {n_wallets or 0} wallets, {money(usd_total or 0)})</h2>
<div class="box scroll"><table><tr><th>Time</th><th class="num">Size</th><th>Wallet</th></tr>{buy_rows}</table></div>
<h2>What the scanner saw each scan</h2>
<div class="box scroll"><table><tr><th>Time</th><th class="num">Score</th><th class="num">Risk</th>
<th class="num">Price</th><th class="num">Mcap</th><th class="num">Liquidity</th></tr>{log_rows}</table></div>
<div class="note">Contract: {esc(token)}<br>Recorded data has gaps whenever the phone sleeps.
Research tool only, not financial advice.</div>"""
    return page(f"{symbol} - {APP_NAME}", body)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def authorized(self):
        if not PASSWORD:
            return True
        header = self.headers.get("Authorization", "")
        if header.startswith("Basic "):
            try:
                user_pass = base64.b64decode(header[6:]).decode("utf-8", "ignore")
                return user_pass.split(":", 1)[-1] == PASSWORD
            except Exception:
                return False
        return False

    def send(self, code, text, ctype="text/html; charset=utf-8", extra=None):
        data = text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.authorized():
            self.send(401, "Password needed", "text/plain",
                      {"WWW-Authenticate": 'Basic realm="Token Scout"'})
            return
        path = urlparse(self.path).path.rstrip("/") or "/"
        try:
            if path == "/":
                self.send(200, home())
            elif path == "/health":
                self.send(200, "ok", "text/plain")
            elif path.startswith("/coin/"):
                parts = path.split("/")
                result = coin(parts[2], parts[3]) if len(parts) == 4 else None
                if result:
                    self.send(200, result)
                else:
                    self.send(404, page("Not found", f'<a href="/">&larr; {esc(APP_NAME)}</a><h1>Not found</h1>'))
            else:
                self.send(404, page("Not found", f'<a href="/">&larr; {esc(APP_NAME)}</a><h1>Not found</h1>'))
        except Exception as e:
            self.send(500, page("Error", f"<h1>Something went wrong</h1><p>{esc(type(e).__name__)}</p>"))


if HOST != "127.0.0.1" and not PASSWORD:
    print("STOP: you set WEB_HOST to share the page but there is no WEB_PASSWORD in .env.")
    print("Add a line like WEB_PASSWORD=choose-something-long to .env, or remove WEB_HOST.")
    raise SystemExit(1)

print(f"{APP_NAME} page running at http://{HOST}:{PORT}  (CTRL + C to stop)")
try:
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
except KeyboardInterrupt:
    print("\nStopped.")
