import calendar
import html
import sqlite3
import sys
import time

import requests

DB_FILE = "tokens.db"
GT = "https://api.geckoterminal.com/api/v2"
HEADERS = {"Accept": "application/json;version=20230302"}
CALL_GAP = 8
MAX_PAGES = 12

EXPLORERS = {
    "solana": "https://solscan.io/tx/",
    "eth": "https://etherscan.io/tx/",
    "base": "https://basescan.org/tx/",
    "bsc": "https://bscscan.com/tx/",
}
DEX_CHAIN = {"solana": "solana", "eth": "ethereum", "base": "base", "bsc": "bsc"}

db = sqlite3.connect(DB_FILE, timeout=30)


def q(sql, params=()):
    try:
        return db.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []


def esc(x):
    return html.escape(str(x))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def money(x):
    if not x:
        return "-"
    return f"${x:,.0f}" if x >= 100 else f"${x:,.2f}"


def price_fmt(p):
    if not p:
        return "-"
    if p >= 1:
        return f"${p:,.4f}"
    return f"${p:.10f}".rstrip("0")


def tstr(ts):
    return time.strftime("%m-%d %H:%M", time.localtime(ts))


def get_json(url):
    for attempt in range(3):
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                print("  rate limit reached, waiting 30s...")
                time.sleep(30)
            else:
                print("  GeckoTerminal status:", r.status_code)
        except Exception as e:
            print("  request failed:", type(e).__name__)
        time.sleep(2 ** attempt)
    return None


def iso_to_ts(s):
    try:
        return calendar.timegm(time.strptime(str(s)[:19], "%Y-%m-%dT%H:%M:%S"))
    except (ValueError, TypeError):
        return 0


def fetch_candles(chain, pool, sent_at):
    age = time.time() - sent_at
    if age < 20 * 3600:
        url = f"{GT}/networks/{chain}/pools/{pool}/ohlcv/minute?aggregate=15&limit=96"
        step = 900
    else:
        url = f"{GT}/networks/{chain}/pools/{pool}/ohlcv/hour?aggregate=1&limit=168"
        step = 3600
    data = get_json(url)
    time.sleep(CALL_GAP)
    rows = []
    try:
        for r in data["data"]["attributes"]["ohlcv_list"]:
            rows.append((int(r[0]), num(r[1]), num(r[2]), num(r[3]), num(r[4]), num(r[5])))
    except (TypeError, KeyError, IndexError):
        pass
    rows.sort()
    return rows, step


def fetch_trades(chain, pool):
    data = get_json(f"{GT}/networks/{chain}/pools/{pool}/trades")
    time.sleep(CALL_GAP)
    out = []
    try:
        for t in data["data"]:
            a = t.get("attributes") or {}
            kind = a.get("kind") or "?"
            price = num(a.get("price_to_in_usd") if kind == "buy"
                        else a.get("price_from_in_usd"))
            out.append({
                "ts": iso_to_ts(a.get("block_timestamp")),
                "kind": kind,
                "usd": num(a.get("volume_in_usd")),
                "price": price,
                "wallet": a.get("tx_from_address") or "",
                "tx": a.get("tx_hash") or "",
            })
    except (TypeError, KeyError):
        pass
    out.sort(key=lambda x: -x["ts"])
    return out


def candle_svg(candles, step, sent_at):
    if len(candles) < 2:
        return '<div class="muted">No chart data available for this pool.</div>'
    w, h_price, h_vol, pad_l, pad_r = 860, 240, 60, 60, 10
    t0, t1 = candles[0][0], candles[-1][0] + step
    lo = min(c[3] for c in candles if c[3] > 0) if any(c[3] > 0 for c in candles) else 0
    hi = max(c[2] for c in candles)
    span = (hi - lo) or 1
    vmax = max(c[5] for c in candles) or 1
    plot_w = w - pad_l - pad_r

    def x(ts):
        return pad_l + (ts - t0) / (t1 - t0) * plot_w

    def y(p):
        return 10 + (hi - p) / span * (h_price - 20)

    cw = max(1.5, plot_w * step / (t1 - t0) * 0.7)
    parts = [f'<svg width="{w}" height="{h_price + h_vol + 30}" '
             f'viewBox="0 0 {w} {h_price + h_vol + 30}">']
    for frac in (0, 0.5, 1):
        p = lo + span * frac
        yy = y(p)
        parts.append(f'<line x1="{pad_l}" x2="{w - pad_r}" y1="{yy:.1f}" y2="{yy:.1f}" '
                     f'stroke="#eee"/><text x="{pad_l - 6}" y="{yy + 4:.1f}" font-size="10" '
                     f'text-anchor="end" fill="#888">{esc(price_fmt(p))}</text>')
    for ts, o, hh, ll, c, v in candles:
        col = "#1a7f4b" if c >= o else "#c0392b"
        cx = x(ts) + cw / 2
        parts.append(f'<line x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(hh):.1f}" y2="{y(ll):.1f}" '
                     f'stroke="{col}"/>')
        top, bot = y(max(o, c)), y(min(o, c))
        parts.append(f'<rect x="{x(ts):.1f}" y="{top:.1f}" width="{cw:.1f}" '
                     f'height="{max(1, bot - top):.1f}" fill="{col}"/>')
        vh = v / vmax * (h_vol - 8)
        parts.append(f'<rect x="{x(ts):.1f}" y="{h_price + h_vol - vh:.1f}" width="{cw:.1f}" '
                     f'height="{vh:.1f}" fill="{col}" opacity="0.45"/>')
    if t0 <= sent_at <= t1:
        ax = x(sent_at)
        parts.append(f'<line x1="{ax:.1f}" x2="{ax:.1f}" y1="0" y2="{h_price + h_vol}" '
                     f'stroke="#1a56db" stroke-dasharray="4 3"/>'
                     f'<text x="{ax + 4:.1f}" y="12" font-size="11" fill="#1a56db">alert</text>')
    for frac in (0, 0.5, 1):
        ts = t0 + (t1 - t0) * frac
        anchor = "start" if frac == 0 else "end" if frac == 1 else "middle"
        parts.append(f'<text x="{pad_l + plot_w * frac:.1f}" y="{h_price + h_vol + 18}" '
                     f'font-size="10" fill="#888" text-anchor="{anchor}">{esc(tstr(ts))}</text>')
    parts.append("</svg>")
    return "".join(parts)


def line_svg(series_list):
    n = max((len(v) for _, _, v in series_list), default=0)
    if n < 2:
        return '<div class="muted">Not enough scans recorded yet.</div>'
    w, h = 420, 90
    parts = [f'<svg width="{w}" height="{h + 14}" viewBox="0 0 {w} {h + 14}">']
    for val in (0, 50, 100):
        yy = h - val / 100 * (h - 6) - 3
        parts.append(f'<line x1="26" x2="{w}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#eee"/>'
                     f'<text x="22" y="{yy + 3:.1f}" font-size="9" text-anchor="end" '
                     f'fill="#888">{val}</text>')
    for label, color, vals in series_list:
        pts = " ".join(f"{26 + i * (w - 28) / (len(vals) - 1):.1f},"
                       f"{h - min(100, max(0, v)) / 100 * (h - 6) - 3:.1f}"
                       for i, v in enumerate(vals))
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.5" points="{pts}"/>')
    lx = 30
    for label, color, _ in series_list:
        parts.append(f'<text x="{lx}" y="{h + 11}" font-size="10" fill="{color}">{esc(label)}</text>')
        lx += 70
    parts.append("</svg>")
    return "".join(parts)


def short(s, n=6):
    return s if len(s) <= 2 * n + 1 else s[:n] + "..." + s[-n:]


def build_page(chain, pool, symbol, token, sent_at, score, risk, entry, fdv):
    print(f"Building {symbol} ({chain})...")
    candles, step = fetch_candles(chain, pool, sent_at)
    trades = fetch_trades(chain, pool)
    log = q("SELECT ts, score, risk, price_usd, fdv, liquidity FROM momentum_log "
            "WHERE chain = ? AND pool = ? ORDER BY ts", (chain, pool))
    followed = q("SELECT ts, price_usd FROM alert_prices WHERE chain = ? AND pool = ? "
                 "ORDER BY ts", (chain, pool))

    now_price = (candles[-1][4] if candles else 0) or (followed[-1][1] if followed else 0)
    change = (now_price / entry - 1) * 100 if entry and now_price else None
    cls = "muted" if change is None else "up" if change >= 0 else "down"
    change_txt = "-" if change is None else f"{change:+.0f}%"

    buys = [t for t in trades if t["kind"] == "buy"]
    sells = [t for t in trades if t["kind"] == "sell"]
    buy_usd, sell_usd = sum(t["usd"] for t in buys), sum(t["usd"] for t in sells)
    wallets = {}
    for t in trades:
        wallets.setdefault(t["wallet"], [0, 0.0])
        wallets[t["wallet"]][0] += 1
        wallets[t["wallet"]][1] += t["usd"]
    top_wallets = sorted(wallets.items(), key=lambda kv: -kv[1][1])[:5]
    biggest = max(trades, key=lambda t: t["usd"], default=None)
    total_usd = sum(t["usd"] for t in trades)
    top_share = (top_wallets[0][1][1] / total_usd * 100) if top_wallets and total_usd else 0

    expl = EXPLORERS.get(chain, "")

    def tx_link(t):
        if expl and t["tx"]:
            return '<a href="' + esc(expl + t["tx"]) + '" target="_blank">view</a>'
        return ""

    trade_rows = "".join(
        f"<tr><td>{esc(tstr(t['ts']))}</td>"
        f'<td class="{"up" if t["kind"] == "buy" else "down"}"><b>{esc(t["kind"].upper())}</b></td>'
        f'<td class="num">{money(t["usd"])}</td><td class="num">{esc(price_fmt(t["price"]))}</td>'
        f"<td>{esc(short(t['wallet']))}</td><td>{tx_link(t)}</td></tr>"
        for t in trades[:100]) or '<tr><td colspan="6" class="muted">No trade data returned.</td></tr>'

    wallet_rows = "".join(
        f'<tr><td>{esc(short(w))}</td><td class="num">{c}</td><td class="num">{money(v)}</td></tr>'
        for w, (c, v) in top_wallets) or '<tr><td colspan="3" class="muted">-</td></tr>'

    log_rows = "".join(
        f'<tr><td>{esc(tstr(ts))}</td><td class="num">{sc:.0f}</td><td class="num">{rk:.0f}</td>'
        f'<td class="num">{esc(price_fmt(p))}</td><td class="num">{money(f)}</td>'
        f'<td class="num">{money(l)}</td></tr>'
        for ts, sc, rk, p, f, l in reversed(log[-40:])) or \
        '<tr><td colspan="6" class="muted">No scans recorded.</td></tr>'

    score_chart = line_svg([("score", "#1a56db", [r[1] for r in log[-120:]]),
                            ("risk", "#c0392b", [r[2] for r in log[-120:]])])
    dex = f"https://dexscreener.com/{DEX_CHAIN.get(chain, chain)}/{pool}"
    gt = f"https://www.geckoterminal.com/{chain}/pools/{pool}"
    biggest_txt = money(biggest["usd"]) if biggest else "-"
    candle_label = "15-minute" if step == 900 else "1-hour"

    page = f"""<!doctype html><html><head><meta charset="utf-8">
<title>{esc(symbol)} - Token Scout</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:24px;color:#1c1e21;background:#fafafa}}
h1{{font-size:20px;margin:0}} h2{{font-size:15px;margin:26px 0 8px}}
a{{color:#1a56db}} .sub{{color:#666;font-size:13px;margin-top:4px}}
.tiles{{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}}
.tile{{background:#fff;border:1px solid #e3e3e3;border-radius:8px;padding:10px 16px;min-width:130px}}
.tile .v{{font-size:20px;font-weight:600}} .tile .l{{font-size:12px;color:#666}}
table{{border-collapse:collapse;background:#fff;border:1px solid #e3e3e3;font-size:13px}}
th,td{{padding:5px 12px;text-align:left;border-bottom:1px solid #eee}}
th{{font-size:12px;color:#666}} .num{{text-align:right;font-variant-numeric:tabular-nums}}
.up{{color:#1a7f4b}} .down{{color:#c0392b}} .muted{{color:#999}}
.box{{background:#fff;border:1px solid #e3e3e3;border-radius:8px;padding:10px;display:inline-block}}
.scroll{{max-height:420px;overflow:auto;display:inline-block}}
</style></head><body>
<a href="dashboard.html">&larr; dashboard</a>
<h1>{esc(symbol)} <span class="muted" style="font-size:14px">{esc(chain)}</span></h1>
<div class="sub">Alerted {esc(tstr(sent_at))} &middot; page built {esc(tstr(time.time()))} &middot;
<a href="{esc(dex)}" target="_blank">DexScreener</a> &middot;
<a href="{esc(gt)}" target="_blank">GeckoTerminal</a> &middot; pool {esc(short(pool, 8))}</div>
<div class="tiles">
<div class="tile"><div class="v">{esc(price_fmt(entry))}</div><div class="l">price at alert</div></div>
<div class="tile"><div class="v">{esc(price_fmt(now_price))}</div><div class="l">latest price</div></div>
<div class="tile"><div class="v {cls}">{esc(change_txt)}</div><div class="l">change since alert</div></div>
<div class="tile"><div class="v">{money(fdv)}</div><div class="l">market cap at alert</div></div>
<div class="tile"><div class="v">{score:.0f} / {risk:.0f}</div><div class="l">score / risk at alert</div></div>
</div>
<h2>Price chart ({candle_label} candles, volume below)</h2>
<div class="box">{candle_svg(candles, step, sent_at)}</div>
<h2>Recent transactions summary (last {len(trades)} trades)</h2>
<div class="tiles">
<div class="tile"><div class="v up">{len(buys)}</div><div class="l">buys &middot; {money(buy_usd)}</div></div>
<div class="tile"><div class="v down">{len(sells)}</div><div class="l">sells &middot; {money(sell_usd)}</div></div>
<div class="tile"><div class="v">{len(wallets)}</div><div class="l">different wallets</div></div>
<div class="tile"><div class="v">{biggest_txt}</div><div class="l">biggest trade</div></div>
<div class="tile"><div class="v">{top_share:.0f}%</div><div class="l">of volume from top wallet</div></div>
</div>
<h2>Most active wallets</h2>
<table><tr><th>Wallet</th><th class="num">Trades</th><th class="num">Volume</th></tr>{wallet_rows}</table>
<div class="sub" style="max-width:700px">A few wallets making most of the volume, or one wallet doing many
trades, can mean fake volume. Normal activity has many wallets with different trade sizes.</div>
<h2>Latest transactions (up to 100)</h2>
<div class="scroll"><table><tr><th>Time</th><th>Type</th><th class="num">Size</th>
<th class="num">Price</th><th>Wallet</th><th>Tx</th></tr>{trade_rows}</table></div>
<h2>What the scanner saw (score and risk each scan)</h2>
<div class="box">{score_chart}</div>
<div class="scroll" style="margin-top:10px"><table><tr><th>Time</th><th class="num">Score</th>
<th class="num">Risk</th><th class="num">Price</th><th class="num">Mcap</th>
<th class="num">Liquidity</th></tr>{log_rows}</table></div>
<div class="sub" style="margin-top:24px;max-width:700px">Trade data covers the last 24 hours
(maximum 300 trades) from GeckoTerminal. Research tool only, not financial advice.</div>
</body></html>"""
    name = f"coin_{chain}_{pool[:10]}.html"
    with open(name, "w", encoding="utf-8") as f:
        f.write(page)
    print("  saved", name)


def main():
    want = sys.argv[1].lower() if len(sys.argv) > 1 else None
    rows = q("SELECT chain, pool, symbol, token, sent_at, score, risk, price_usd, fdv "
             "FROM momentum_alerts ORDER BY sent_at DESC")
    if want:
        rows = [r for r in rows if r[2].lower() == want]
    seen, picked = set(), []
    for r in rows:
        if (r[0], r[1]) in seen:
            continue
        seen.add((r[0], r[1]))
        picked.append(r)
    picked = picked[:MAX_PAGES]
    if not picked:
        print("No matching alerts found.")
        return
    print(f"Building {len(picked)} page(s). Each takes about 20 seconds (free rate limit).")
    for r in picked:
        build_page(*r)
    print("Done. Open dashboard.html and click a token name.")


main()