"""scorecard.py (read-only): one line per rule. How did coins that each rule blocked (or turned into a watch) do on paper?
Paper = sell at +50% or stop at -30%, rug = loss, no fees. 1.00x = break even. Verdict uses a +/-2 margin of error and needs 20+ coins."""
import sqlite3, time, math
db = sqlite3.connect("tokens.db"); now = time.time()
DAYS = 30
NAMES = {"weak momentum": "Weak momentum (1h under +10%)", "repeat wallets": "Repeat wallets", "security check": "Security check",
         "creator rugged before": "Creator rugged before", "creator risk": "Creator risk", "no big run": "No big run (24h under +100%)",
         "market cap above $5M": "Market cap above $5M", "too young": "Too young (under 2h)", "overextended": "Overextended",
         "liquidity not locked": "Liquidity not locked", "risk above limit": "Risk above limit", "same name as larger token": "Copied name",
         "bot-like buying": "Bot-like buying", "falling knife": "Falling knife", "Base test: watch only": "Base (watch only)",
         "liquidity above market cap": "Liquidity above mcap"}
def sim(rows, p0):
    ps = [(p, l or 0) for _, p, l in rows if p]
    if not ps: return None
    for p, l in ps:
        if l < 3000: return 0.7 if p / p0 < 0.7 else min(p / p0, 1.5)
        if p >= 1.5 * p0: return 1.5
        if p <= 0.7 * p0: return 0.7
    return min(ps[-1][0] / p0, 1.5)
def stat(xs):
    n = len(xs)
    if n < 2: return n, None, None
    m = sum(xs) / n; sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1)); return n, m, 2 * sd / math.sqrt(n)
by = {}
for ch, pool, reason, fs, p0 in db.execute("select chain,pool,reason,first_seen,price_usd from shadow where price_usd>0 and first_seen>? and first_seen<?", (now - DAYS * 86400, now - 6 * 3600)):
    rows = db.execute("select ts,price_usd,liquidity from shadow_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, fs)).fetchall()
    if len(rows) < 3: continue
    r = sim(rows, p0)
    if r is None: continue
    keys = [x.split(":")[0].strip() for x in reason[6:].split(" + ")] if reason.startswith("watch ") else [reason]
    for k in keys:
        if k.startswith("re-alert"): k = "re-alert"
        by.setdefault(k, set()).add((ch, pool, r))
base = []
for ch, pool, sent, p0 in db.execute("select chain,pool,sent_at,price_usd from momentum_alerts where price_usd>0 and sent_at>? and sent_at<?", (now - DAYS * 86400, now - 6 * 3600)):
    rows = db.execute("select ts,price_usd,liquidity from alert_prices where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall()
    r = sim(rows, p0) if rows else None
    if r is not None: base.append(r)
out = []
n, m, e = stat(base)
out.append(f"RULE SCORECARD (last {DAYS} days, paper: sell +50% / stop -30%, 1.00x = break even)")
if m is not None: out.append(f"Alerts we sent: {n} coins, avg {m:.2f}x (+/-{e:.2f})")
out.append("Blocked coins that did WELL = rule may cost you. Blocked coins that did BADLY = rule is saving you.")
res = []
for k, s in by.items():
    n, m, e = stat([x[2] for x in s])
    res.append((k, n, m, e))
for k, n, m, e in sorted([r for r in res if r[1] >= 10], key=lambda r: -r[1]):
    nm = NAMES.get(k, k)[:30]
    if k in ("security check", "safety check (authority/sellability)"): v = "keep: blocked prices are often honeypot illusions"
    elif n < 20 or m is None: v = "too few coins"
    elif m + e < 0.95: v = "WORKING (blocked coins lost)"
    elif m - e > 1.0: v = "HURTING? (blocked coins profited)"
    else: v = "unclear"
    out.append(f"{nm:30} {n:3d} coins | {m:.2f}x +/-{e:.2f} | {v}" if m is not None else f"{nm:30} {n:3d} coins | {v}")

# Dec 31: narrative / community groups (coins we alerted or watched, with token info logged by narrlog.py)
try:
    data = []
    for tb, pt in (("momentum_alerts", "alert_prices"), ("watch_alerts", "shadow_prices")):
        for ch, pool, sent, p0 in db.execute(f"select chain,pool,sent_at,price_usd from {tb} where price_usd>0 and sent_at<?", (now - 6 * 3600,)):
            nr = db.execute("select twitter,telegram,website,got_info from narr_log where chain=? and pool=?", (ch, pool)).fetchone()
            if not nr or not nr[3]: continue
            rows = db.execute(f"select ts,price_usd,liquidity from {pt} where chain=? and pool=? and ts>=? order by ts", (ch, pool, sent)).fetchall()
            r = sim(rows, p0) if rows else None
            if r is not None: data.append((bool(nr[0]), bool(nr[1]), bool(nr[2]), r))
    out.append("")
    out.append(f"NARRATIVE CHECK (alerted/watched coins with logged info: {len(data)}; needs 20+ per group to mean anything)")
    for title, f in (("Has X, website or Telegram", lambda d: d[0] or d[1] or d[2]), ("Has X handle", lambda d: d[0]), ("Has website", lambda d: d[2])):
        for lab, g in (("yes", [d[3] for d in data if f(d)]), ("no ", [d[3] for d in data if not f(d)])):
            n, m, e = stat(g)
            out.append(f"{title[:27]:27} {lab} {n:3d} coins | " + (f"{m:.2f}x +/-{e:.2f}" if m is not None and n >= 5 else "too few") + ("  (thin)" if n < 20 else ""))
except Exception as ex:
    out.append("narrative check failed: " + type(ex).__name__)
out.append("Note: coins that die at once can lack price data, so numbers lean a little positive. Small samples. Not advice.")
print("\n".join(out))
