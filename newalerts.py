"""newalerts.py (read-only): alerts + watch of the last 30h: age at alert, mcap, and how they are doing now."""
import sqlite3, time, requests
db = sqlite3.connect("tokens.db"); now = time.time()
T = lambda t: time.strftime("%d %H:%M", time.gmtime(t + 3600))
M = {"solana": "solana", "eth": "ethereum", "bsc": "bsc"}
for tb, tag, pc, fc in (("momentum_alerts", "ALERT", "price_usd", "fdv"), ("watch_alerts", "WATCH", "price_usd", "fdv")):
    try: cols = [c[1] for c in db.execute(f"pragma table_info({tb})")]
    except Exception: continue
    pc = pc if pc in cols else "price0"; fc = fc if fc in cols else "fdv0"
    for chain, pool, sym, sent, p0, fdv in db.execute(f"select chain,pool,symbol,sent_at,{pc},{fc} from {tb} where sent_at>? order by sent_at", (now - 30 * 3600,)):
        c = db.execute("select first_seen,age_h from candidates where chain=? and pool=? order by first_seen limit 1", (chain, pool)).fetchone()
        age = (c[1] + (sent - c[0]) / 3600) if c and c[1] is not None else None
        try:
            p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{M.get(chain, chain)}/{pool}", timeout=20).json().get("pairs") or [None])[0]
            ln = f"{float(p['priceUsd'])/p0:.2f}x liq ${float((p.get('liquidity') or {}).get('usd') or 0)/1e3:,.0f}k" if p and p.get("priceUsd") and p0 else "no live"
        except Exception: ln = "no live"
        a = "?" if age is None else (f"{age*60:.0f} min" if age < 1 else f"{age:.0f} h" if age < 48 else f"{age/24:.1f} d")
        print(f"{tag} {sym[:12]:12} {chain[:3]} {T(sent)} | age at alert {a} | mcap ${fdv/1e3:,.0f}k | now {ln}")
        time.sleep(1)
