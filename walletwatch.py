"""walletwatch.py: LOG-ONLY test. After a coin is alerted or watched, record what the creator and the biggest holders hold, about every 30 min for 8 hours.
Question we are testing: do insiders sell BEFORE the liquidity drains (a usable early warning), or only at the same time? Never sends alerts, never blocks.
Usage: python walletwatch.py            -> one round (called by the scanner workflow)
       python walletwatch.py --test     -> snapshot the newest alert on solana and eth, print, keep nothing important"""
import os, sqlite3, sys, time
import requests

WINDOW_H = 8; EVERY = 1500; MAX_PER_RUN = 4
GP = {"eth": 1, "bsc": 56}
DEAD = {"0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}

def num(x):
    try: return float(x)
    except Exception: return 0.0

def snap_sol(token):
    """Returns (creator, {wallet: pct of supply}, creator pct) for the top 10 holders. Uses RugCheck's holder list (one free call; Helius getTokenAccounts
    is throttled too hard on the free plan). A single wallet over 30% is treated as the pool and skipped."""
    d = None
    for i in range(3):
        try:
            r = requests.get(f"https://api.rugcheck.xyz/v1/tokens/{token}/report", timeout=25)
            if r.status_code == 200: d = r.json(); break
        except Exception: pass
        time.sleep(4)
    if not d: return None
    th = d.get("topHolders") or []
    rows = [((h.get("owner") or h.get("address")), num(h.get("pct"))) for h in th if (h.get("owner") or h.get("address"))]
    rows = [(w, p) for w, p in rows if p < 30][:10]
    if not rows: return None
    creator = d.get("creator")
    cp = dict(rows).get(creator, 0.0) if creator else None
    return creator, dict(rows), cp

def snap_evm(chain, token):
    r = (requests.get(f"https://api.gopluslabs.io/api/v1/token_security/{GP[chain]}", params={"contract_addresses": token}, timeout=25).json().get("result") or {}).get(token.lower()) or {}
    if not r: return None
    hl = [h for h in (r.get("holders") or []) if str(h.get("is_contract")) != "1" and str(h.get("is_locked")) != "1" and (h.get("address") or "").lower() not in DEAD]
    top = {h["address"].lower(): num(h.get("percent")) * 100 for h in hl[:10]}
    return (r.get("creator_address") or "").lower() or None, top, num(r.get("creator_percent")) * 100

def due(db, limit):
    now = time.time(); out = []
    for tb in ("momentum_alerts", "watch_alerts"):
        q = f"select chain,pool,symbol,sent_at{',token' if tb=='momentum_alerts' else ',NULL'} from {tb} where sent_at>? and chain in ('solana','eth','bsc')"
        for ch, pool, sym, sent, tok in db.execute(q, (now - WINDOW_H * 3600,)):
            last = db.execute("select max(ts) from ww_snap where chain=? and pool=?", (ch, pool)).fetchone()[0]
            if last and now - last < EVERY: continue
            out.append((last or 0, ch, pool, sym, sent, tok))
    out.sort(); seen = set(); res = []
    for last, ch, pool, sym, sent, tok in out:
        if (ch, pool) in seen: continue
        seen.add((ch, pool)); res.append((ch, pool, sym, sent, tok))
    return res[:limit]

def token_of(ch, pool, tok):
    if tok: return tok
    d = requests.get(f"https://api.dexscreener.com/latest/dex/pairs/{ {'eth':'ethereum','bsc':'bsc','solana':'solana'}[ch] }/{pool}", timeout=20).json()
    p = (d.get("pairs") or [None])[0]
    return p["baseToken"]["address"] if p else None

def record(db, ch, pool, token, now=None):
    now = now or time.time()
    s = snap_sol(token) if ch == "solana" else snap_evm(ch, token)
    if not s: return False
    creator, top, cp = s
    for w, pct in top.items(): db.execute("insert into ww_snap values (?,?,?,?,?,?)", (ch, pool, now, "top", w, pct))
    if creator and cp is not None: db.execute("insert into ww_snap values (?,?,?,?,?,?)", (ch, pool, now, "creator", creator, cp))
    db.commit(); return True

def main():
    db = sqlite3.connect("tokens.db", timeout=30)
    db.execute("create table if not exists ww_snap (chain text, pool text, ts real, kind text, wallet text, pct real)")
    db.execute("create index if not exists ww_i on ww_snap (chain, pool, ts)")
    n = 0
    for ch, pool, sym, sent, tok in due(db, MAX_PER_RUN):
        try:
            t = token_of(ch, pool, tok)
            if t and record(db, ch, pool, t): n += 1; time.sleep(1)
        except Exception as e: print("walletwatch failed:", type(e).__name__)
    print("walletwatch: snapshots taken:", n)

if __name__ == "__main__":
    if "--test" in sys.argv:
        db = sqlite3.connect("tokens.db"); db.execute("create table if not exists ww_snap (chain text, pool text, ts real, kind text, wallet text, pct real)")
        for ch in ("solana", "eth"):
            r = db.execute("select pool,token,symbol from momentum_alerts where chain=? and token is not null order by sent_at desc limit 1", (ch,)).fetchone()
            if not r: continue
            try: s = snap_sol(r[1]) if ch == "solana" else snap_evm(ch, r[1])
            except Exception as e: print("==", ch, r[2], "failed:", type(e).__name__, str(e)[:60]); continue
            print("==", ch, r[2], "| result:", "none (no data)" if not s else f"creator {str(s[0])[:10]} holds {s[2] if s[2] is None else round(s[2],2)}% | top10 total {sum(s[1].values()):.1f}% | wallets {len(s[1])}")
    else: main()
