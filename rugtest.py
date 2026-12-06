"""Test: does RugCheck's report separate our rugged alerts from the others? (free public API, no key)"""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db")
rows = db.execute("SELECT symbol, chain, pool, token, sent_at, price_usd FROM momentum_alerts WHERE chain='solana' ORDER BY sent_at").fetchall()
for sym, ch, pool, token, t0, entry in rows:
    px = [r[0] for r in db.execute("SELECT price_usd FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (ch, pool, t0)) if r[0]]
    now = (px[-1] / entry - 1) * 100 if px and entry else 0
    try:
        r = requests.get(f"https://api.rugcheck.xyz/v1/tokens/{token}/report", timeout=25)
        if r.status_code != 200:
            print(f"{sym:9} now {now:+4.0f}% | rugcheck status {r.status_code}"); time.sleep(3); continue
        d = r.json()
        risks = [x.get("name") + "(" + str(x.get("level")) + ")" for x in (d.get("risks") or [])]
        ins = d.get("insiderNetworks") or []
        ins_n = sum((n.get("size") or 0) for n in ins) if isinstance(ins, list) else 0
        top = d.get("topHolders") or []
        insider_hold = sum((h.get("pct") or 0) for h in top if h.get("insider"))
        top10 = sum((h.get("pct") or 0) for h in top[:10])
        print(f"{sym:9} now {now:+4.0f}% | score_norm {d.get('score_normalised')} rugged {d.get('rugged')} | insider networks {len(ins)} wallets {ins_n} | insider% in top {insider_hold:.1f} | top10 {top10:.1f}% | risks {risks[:5]}")
    except Exception as e:
        print(f"{sym:9} now {now:+4.0f}% | failed {type(e).__name__}")
    time.sleep(3)
