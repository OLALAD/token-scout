"""cluster.py: a simple wallet-cluster ("bundle") check for Solana coins, like a small Bubblemaps.
Idea: look at the biggest holders and ask Helius who first funded each wallet. Wallets that share a funder are probably one person.
Returns how much of the supply sits in the biggest linked group. Display-only for now; never blocks by itself."""
import os, sqlite3, time
import requests
import holders

KEY = os.getenv("HELIUS_API_KEY")
TOP_N = 12


def _db():
    db = sqlite3.connect("tokens.db", timeout=30)
    db.execute("CREATE TABLE IF NOT EXISTS wallet_funder (wallet TEXT PRIMARY KEY, funder TEXT, ts REAL)")
    return db


def funded_by(wallet, db):
    row = db.execute("SELECT funder FROM wallet_funder WHERE wallet=?", (wallet,)).fetchone()
    if row:
        return row[0] or None
    try:
        r = requests.get(f"https://api.helius.xyz/v1/wallet/{wallet}/funded-by", params={"api-key": KEY}, timeout=15)
        if r.status_code == 404:
            funder = ""                       # no funding found, remember that
        elif r.status_code != 200:
            return None                       # unavailable now, do not cache
        else:
            funder = (r.json() or {}).get("funder") or ""
    except Exception:
        return None
    db.execute("INSERT OR REPLACE INTO wallet_funder VALUES (?,?,?)", (wallet, funder, time.time()))
    db.commit()
    return funder or None


def check(mint):
    """Returns dict(ok, pct, linked, looked, summary) or dict(ok=False, summary=...)."""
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
