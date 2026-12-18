"""cluster.py: a simple wallet-cluster ("bundle") check for Solana coins, like a small Bubblemaps.
Idea: look at the biggest holders and ask Helius who first funded each wallet. Wallets that share a funder are probably one person.
Returns how much of the supply sits in the biggest linked group. Display-only for now; never blocks by itself."""
import os, sqlite3, time
import requests
import holders

KEY = os.getenv("HELIUS_API_KEY")
TOP_N = 10
PACE = 0.6      # seconds between Helius calls: the free plan answers 429 (slow down) when we go faster


def _db():
    db = sqlite3.connect("tokens.db", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS wallet_funder (wallet TEXT PRIMARY KEY, funder TEXT, ts REAL)")
    return db


def funded_by(wallet, db):
    """Who first sent this wallet SOL? Reads the wallet's oldest transactions from Helius (free route). Fresh wallets, the ones that
    matter for bundles, have few transactions; an old busy wallet (over 300 transactions) is left as unknown."""
    row = db.execute("SELECT funder FROM wallet_funder WHERE wallet=?", (wallet,)).fetchone()
    if row:
        return row[0] or None
    before, oldest = None, None
    try:
        for _ in range(3):
            params = {"api-key": KEY, "limit": 100}
            if before:
                params["before"] = before
            time.sleep(PACE)
            r = requests.get(f"https://api.helius.xyz/v0/addresses/{wallet}/transactions", params=params, timeout=20)
            if r.status_code == 429:
                time.sleep(2.5)
                r = requests.get(f"https://api.helius.xyz/v0/addresses/{wallet}/transactions", params=params, timeout=20)
            if r.status_code != 200:
                return None
            txs = r.json() or []
            if not txs:
                break
            oldest = txs[-1]
            before = oldest.get("signature")
            if len(txs) < 100:
                break
        else:
            return None                           # still more history: an old busy wallet, unknown
    except Exception:
        return None
    funder = ""
    # walk the oldest page from the very first transaction forward and take the first incoming SOL transfer
    for tx in reversed(txs):
        for nt in tx.get("nativeTransfers") or []:
            if nt.get("toUserAccount") == wallet and nt.get("fromUserAccount") and nt.get("amount", 0) > 0:
                funder = nt["fromUserAccount"]
                break
        if funder:
            break
    db.execute("INSERT OR REPLACE INTO wallet_funder VALUES (?,?,?)", (wallet, funder, time.time()))
    db.commit()
    return funder or None


_cache = {}
_runs = [0]
MAX_PER_RUN = 12      # at most this many coins per scanner run, so the scan never stalls on Helius


def check(mint):
    """Returns dict(ok, pct, linked, looked, summary) or dict(ok=False, summary=...)."""
    hit = _cache.get(mint)
    if hit and time.time() - hit[0] < 900:
        return hit[1]
    if _runs[0] >= MAX_PER_RUN:
        return {"ok": False, "summary": "Cluster check skipped (limit per run)"}
    _runs[0] += 1
    r = _check(mint)
    _cache[mint] = (time.time(), r)
    return r


def _check(mint):
    if not KEY:
        return {"ok": False, "summary": "Cluster check unavailable (no Helius key)"}
    try:
        owners = holders.get_balances(mint)
    except Exception as e:
        return {"ok": False, "summary": "Cluster check unavailable"}
    total = sum(owners.values())
    if not total:
        return {"ok": False, "summary": "Cluster check: no holders found"}
    ranked = sorted(owners.items(), key=lambda kv: -kv[1])
    if ranked and ranked[0][1] > 0.5 * total:
        ranked = ranked[1:]                   # the pool / bonding curve itself
    top = ranked[:TOP_N]
    db = _db()
    groups = {}
    looked = 0
    for wallet, amt in top:
        f = funded_by(wallet, db)
        if f is None:
            continue
        looked += 1
        groups.setdefault(f, []).append(amt)
    if looked < 5:
        return {"ok": False, "summary": "Cluster check unavailable (too few wallets could be checked)"}
    best = max(groups.items(), key=lambda kv: sum(kv[1]))
    pct = sum(best[1]) / total * 100
    linked = len(best[1])
    summary = f"Linked wallets: {linked} of the top {looked} holders share one funder ({pct:.1f}% of supply)" if linked >= 2 else f"Linked wallets: none found among the top {looked} holders"
    return {"ok": True, "pct": pct if linked >= 2 else 0.0, "linked": linked if linked >= 2 else 0, "looked": looked, "summary": summary}
