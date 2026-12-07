import sqlite3, sys, time, requests
db = sqlite3.connect("tokens.db")
start = float(open("page_start.txt").read().strip())
for sym, ch, pool, tok, t, score, risk, fdv in db.execute("SELECT symbol, chain, pool, token, sent_at, score, risk, fdv FROM momentum_alerts WHERE sent_at>=? ORDER BY sent_at", (start,)).fetchall():
    print(f"=== {sym}  score {score:.0f} risk {risk:.0f} mcap {fdv:,.0f}  token {tok}")
    c = db.execute("SELECT first_seen, age_h, h1, h6, h24, vol1, buyers1, trades1, liq0 FROM candidates WHERE chain=? AND pool=?", (ch, pool)).fetchone()
    print("  candidate row (first_seen age_h h1 h6 h24 vol1 buyers trades liq):", c)
    h = db.execute("SELECT ts, holders, top1, top5, top10, top20 FROM holder_stats WHERE mint=? ORDER BY ts LIMIT 1", (tok,)).fetchone()
    print("  holders at alert (holders, top1, top5, top10, top20 %):", None if not h else tuple(round(x, 1) for x in h[1:]))
    for r in db.execute("SELECT note FROM creator_checks WHERE chain=? AND pool=?", (ch, pool)): print("  creator check:", r[0])
    for r in db.execute("SELECT note FROM safety_checks WHERE chain=? AND pool=?", (ch, pool)): print("  safety check:", r[0])
    try:
        d = requests.get(f"https://api.rugcheck.xyz/v1/tokens/{tok}/report", timeout=25).json()
        print("  RugCheck now: score", d.get("score_normalised"), "| risks", [(x.get("name"), x.get("level")) for x in d.get("risks") or []][:6], "| creator", (d.get("creator") or "")[:8], "| insider networks", len(d.get("insiderNetworks") or []))
    except Exception as e:
        print("  RugCheck failed", type(e).__name__)
    try:
        import lpguard
        print("  pool made by:", lpguard.wallet_made_pool(pool))
    except Exception as e:
        print("  lp check failed", type(e).__name__)
    first = db.execute("SELECT 1 FROM wallet_marks LIMIT 1").fetchone()
    ws = [r[0] for r in db.execute("SELECT DISTINCT wallet FROM wallet_buys WHERE chain=? AND pool=?", (ch, pool))]
    bad = 0
    for w in ws:
        n = db.execute("SELECT COUNT(DISTINCT pool) FROM wallet_marks WHERE wallet=? AND pool!=?", (w, pool)).fetchone()[0]
        bad += n >= 2
    print(f"  wallets recorded buying: {len(ws)} | of them busy in 2+ earlier faded alerts: {bad}")
