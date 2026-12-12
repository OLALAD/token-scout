"""earlybuyers.py (read-only): who bought the Solana coins that ran, right after launch? Do the same wallets show up in several winners, and also in the losers?"""
import sqlite3, time, requests
import creator as C
db = sqlite3.connect("tokens.db")
MAXP = 25      # up to 25,000 signatures looked through per pool to reach the start
rows = db.execute("select pool,token,symbol,sent_at,price_usd from momentum_alerts where chain='solana'").fetchall()
res = []
for pool, tok, sym, sent, p0 in rows:
    pr = [p for p, l in db.execute("select price_usd,liquidity from alert_prices where chain='solana' and pool=? and ts>=?", (pool, sent)) if p]
    best = 0
    for p, l in db.execute("select price_usd,liquidity from alert_prices where chain='solana' and pool=? and ts>=?", (pool, sent)):
        if p and (l or 0) >= 5000: best = max(best, p / p0)
    res.append((best, pool, tok, sym))
win = sorted([r for r in res if r[0] >= 1.6], reverse=True)[:7]
los = sorted([r for r in res if 0 < r[0] < 1.15])[:7]
print("winners:", [(w[3], round(w[0], 2)) for w in win]); print("losers:", [(w[3], round(w[0], 2)) for w in los])
def early_buyers(pool, tok, n=150):
    before, last, reached = None, [], False
    for _ in range(MAXP):
        opts = {"limit": 1000}
        if before: opts["before"] = before
        try: r = C.rpc("getSignaturesForAddress", [pool, opts])
        except Exception as e: print("   rpc error", str(e)[:80]); break
        if not r: reached = True; break
        last = r
        if len(r) < 1000: reached = True; break
        before = r[-1]["signature"]
    sigs = [x["signature"] for x in last if not x.get("err")][-n:]
    buyers = set()
    for i in range(0, len(sigs), 100):
        try:
            tx = requests.post(f"{C.API_URL}/transactions", params={"api-key": C.API_KEY}, json={"transactions": sigs[i:i+100]}, timeout=40).json()
        except Exception as e: print("   parse error", type(e).__name__); continue
        for t in tx if isinstance(tx, list) else []:
            for tt in t.get("tokenTransfers") or []:
                if tt.get("mint") == tok and tt.get("toUserAccount") and t.get("feePayer") == tt["toUserAccount"]:
                    buyers.add(tt["toUserAccount"])
    return buyers, len(sigs), reached
W, L = {}, {}
for grp, lst, store in (("WIN", win, W), ("LOSS", los, L)):
    for best, pool, tok, sym in lst:
        b, n, reached = early_buyers(pool, tok)
        store[sym] = b
        print(f"{grp} {sym}: {len(b)} early buyers from {n} earliest swaps | reached pool start: {reached}")
from collections import Counter
cw = Counter(w for b in W.values() for w in b); cl = Counter(w for b in L.values() for w in b)
multi = [(w, c) for w, c in cw.items() if c >= 2]
print(f"\nwallets that bought early in 2+ winners: {len(multi)}")
for w, c in sorted(multi, key=lambda x: -x[1])[:15]:
    print(f"  {w[:6]}...{w[-5:]} winners {c} ({', '.join(s for s, b in W.items() if w in b)}) | also early in {cl.get(w, 0)} losers")
print(f"of those, also early in 1+ losers: {sum(1 for w, c in multi if cl.get(w))}")
print(f"wallets early in 2+ losers: {sum(1 for c in cl.values() if c >= 2)} (baseline: how common overlap is by chance/bots)")
