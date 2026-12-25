import csv
import sqlite3
import statistics
import time

DB_FILE = "tokens.db"
CSV_FILE = "results.csv"

db = sqlite3.connect(DB_FILE, timeout=30)

MOMENTUM_HORIZONS = [("30m", 1800), ("1h", 3600), ("6h", 6 * 3600), ("24h", 24 * 3600)]
EARLY_HORIZONS = [("10m", 600), ("20m", 1200), ("30m", 1800)]


def q(sql, params=()):
    try:
        return db.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []


def pct(new, old):
    if not old or new is None:
        return None
    return (new / old - 1) * 100


def fmt(x):
    return "  -  " if x is None else f"{x:+.0f}%"


def money(x):
    return "-" if not x else f"${x:,.0f}"


def when(ts):
    return time.strftime("%m-%d %H:%M", time.localtime(ts))


def nearest(series, target, tol):
    best = None
    for ts, price in series:
        d = abs(ts - target)
        if d <= tol and (best is None or d < best[0]):
            best = (d, price)
    return best[1] if best else None


def analyze(alerts, horizons, tol, series_fn):
    now = time.time()
    out = []
    for a in alerts:
        series = [(t, p) for t, p in series_fn(a) if p is not None]
        series.sort()
        entry = a["entry"]
        changes = []
        for _, secs in horizons:
            target = a["sent_at"] + secs
            if target <= now:
                changes.append(pct(nearest(series, target, tol), entry))
            else:
                changes.append(None)
        later = [p for t, p in series if t > a["sent_at"] and p > 0]
        out.append({
            **a,
            "changes": changes,
            "max_up": pct(max(later), entry) if later else None,
            "max_down": pct(min(later), entry) if later else None,
            "latest": pct(series[-1][1], entry)
            if series and series[-1][0] > a["sent_at"] else None,
        })
    return out


def print_section(title, results, horizons):
    print("\n" + "=" * 100)
    print(title)
    print("=" * 100)
    if not results:
        print("No alerts yet.")
        return
    labels = "".join(f"{h:>7}" for h, _ in horizons)
    print(f"{'Token':<14}{'Chain':<9}{'Alerted':<13}{'Mcap then':>12}{labels}"
          f"{'Max up':>9}{'Max down':>10}{'Latest':>8}")
    for r in results:
        cols = "".join(f"{fmt(c):>7}" for c in r["changes"])
        print(f"{r['symbol'][:13]:<14}{r['chain']:<9}{when(r['sent_at']):<13}"
              f"{money(r['mcap']):>12}{cols}"
              f"{fmt(r['max_up']):>9}{fmt(r['max_down']):>10}{fmt(r['latest']):>8}")
    print("\nSummary (change in price since the alert):")
    for i, (label, _) in enumerate(horizons):
        vals = [r["changes"][i] for r in results if r["changes"][i] is not None]
        if not vals:
            print(f"  after {label:<4} no data yet")
        else:
            up = sum(1 for v in vals if v > 0)
            print(f"  after {label:<4} {len(vals)} tokens | {up} up, {len(vals) - up} down"
                  f" | median {statistics.median(vals):+.0f}% | average {statistics.mean(vals):+.0f}%")


def _report_start():
    """Dec 18: reports and the page count only things from page_start.txt on; the database keeps all history."""
    try:
        return float(open("page_start.txt").read().strip())
    except Exception:
        return 0.0


def momentum_section():
    rows = q("SELECT symbol, chain, pool, sent_at, price_usd, fdv "
             "FROM momentum_alerts WHERE sent_at >= %s ORDER BY sent_at" % _report_start())
    alerts = [dict(symbol=r[0], chain=r[1], pool=r[2], sent_at=r[3],
                   entry=r[4], mcap=r[5]) for r in rows]

    def series(a):
        import cleanprices   # Dec 25: drop bad price ticks at collapsing liquidity (e.g. +414,376%)
        raw = list(q("SELECT ts, price_usd, liquidity FROM alert_prices WHERE chain = ? AND pool = ?",
                     (a["chain"], a["pool"])))
        rows = cleanprices.clean_series(raw, a["entry"])
        try:   # the real chart high, so quick spikes between price samples are counted
            hi = q("SELECT high FROM alert_peaks WHERE chain = ? AND pool = ?", (a["chain"], a["pool"]))
            if hi and hi[0][0]:
                best = cleanprices.best_peak(rows, a["entry"], hi[0][0])
                if best > max([p for _, p in rows if p] + [a["entry"]]):
                    rows.append((a["sent_at"] + 1, best))
        except Exception:
            pass
        return rows

    return analyze(alerts, MOMENTUM_HORIZONS, 15 * 60, series)


def solana_early_section():
    rows = q("SELECT a.mint, a.sent_at, COALESCE(t.symbol, '?') FROM alerts a "
             "LEFT JOIN tokens t ON t.mint = a.mint ORDER BY a.sent_at")
    alerts = []
    for mint, sent_at, symbol in rows:
        snaps = q("SELECT taken_at, price_usd, mcap_usd FROM snapshots WHERE mint = ?",
                  (mint,))
        entry = nearest([(t, p) for t, p, m in snaps], sent_at, 120)
        mcap = nearest([(t, m) for t, p, m in snaps], sent_at, 120)
        alerts.append(dict(symbol=symbol, chain="solana", pool=mint,
                           sent_at=sent_at, entry=entry, mcap=mcap))

    def series(a):
        return q("SELECT taken_at, price_usd FROM snapshots WHERE mint = ?", (a["pool"],))

    return analyze(alerts, EARLY_HORIZONS, 120, series)


def evm_early_section():
    rows = q("SELECT a.chain, a.pool, a.sent_at, COALESCE(p.symbol, '?') "
             "FROM evm_alerts a LEFT JOIN evm_pools p "
             "ON p.chain = a.chain AND p.pool = a.pool ORDER BY a.sent_at")
    alerts = []
    for chain, pool, sent_at, symbol in rows:
        snaps = q("SELECT taken_at, price_usd, fdv FROM evm_snapshots "
                  "WHERE chain = ? AND pool = ?", (chain, pool))
        entry = nearest([(t, p) for t, p, f in snaps], sent_at, 180)
        mcap = nearest([(t, f) for t, p, f in snaps], sent_at, 180)
        alerts.append(dict(symbol=symbol, chain=chain, pool=pool,
                           sent_at=sent_at, entry=entry, mcap=mcap))

    def series(a):
        return q("SELECT taken_at, price_usd FROM evm_snapshots "
                 "WHERE chain = ? AND pool = ?", (a["chain"], a["pool"]))

    return analyze(alerts, EARLY_HORIZONS, 180, series)


def write_csv(sections):
    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["section", "token", "chain", "alerted_at", "mcap_at_alert",
                    "horizon", "change_pct", "max_up_pct", "max_down_pct",
                    "latest_pct"])
        for name, results, horizons in sections:
            for r in results:
                for (label, _), change in zip(horizons, r["changes"]):
                    w.writerow([name, r["symbol"], r["chain"], when(r["sent_at"]),
                                r["mcap"], label,
                                "" if change is None else round(change, 1),
                                "" if r["max_up"] is None else round(r["max_up"], 1),
                                "" if r["max_down"] is None else round(r["max_down"], 1),
                                "" if r["latest"] is None else round(r["latest"], 1)])


def main():
    print("RESULTS REPORT  " + time.strftime("%Y-%m-%d %H:%M"))
    sections = [
        ("momentum", momentum_section(), MOMENTUM_HORIZONS),
        ("solana_early", solana_early_section(), EARLY_HORIZONS),
        ("evm_early", evm_early_section(), EARLY_HORIZONS),
    ]
    print_section("MOMENTUM ALERTS (survivors with momentum, all chains)",
                  sections[0][1], MOMENTUM_HORIZONS)
    print_section("EARLY-LAUNCH ALERTS: SOLANA (tracked for 30 minutes after launch)",
                  sections[1][1], EARLY_HORIZONS)
    print_section("EARLY-LAUNCH ALERTS: BASE / BNB CHAIN / ETHEREUM",
                  sections[2][1], EARLY_HORIZONS)
    low = [r for r in sections[0][1] if r['mcap'] and r['mcap'] <= 100000]
    high = [r for r in sections[0][1] if r['mcap'] and r['mcap'] > 100000]
    print_section('MOMENTUM ALERTS: LOW-CAP (market cap up to $100k at alert)', low, MOMENTUM_HORIZONS)
    print_section('MOMENTUM ALERTS: HIGHER-CAP (above $100k at alert)', high, MOMENTUM_HORIZONS)
    write_csv(sections)
    print(f"\nDetails saved to {CSV_FILE} (open it in Excel).")
    print("Reminder: a small number of alerts proves nothing. Judge the filters on"
          " dozens of alerts over many days. Tokens that vanish or lose all"
          " liquidity may show no data rather than -100%.")


main()