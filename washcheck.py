import requests

import gtlimit

GT = "https://api.geckoterminal.com/api/v2"
HEADERS = {"Accept": "application/json;version=20230302"}


def wash_check(network, pool):
    """Look at the last 300 trades. Returns (blocked, note)."""
    rows = None
    for attempt in range(3):   # Dec 11: retry through the shared limiter instead of silently skipping the check on a 429
        try:
            gtlimit.wait()
            r = requests.get(f"{GT}/networks/{network}/pools/{pool}/trades",
                             headers=HEADERS, timeout=20)
            if r.status_code == 200:
                rows = r.json().get("data", [])
                break
            if r.status_code == 429:
                gtlimit.penalize(gtlimit.backoff(r, attempt))
                continue
            break
        except Exception:
            break
    if rows is None:
        return False, "unavailable"   # the caller shows a visible warning instead of passing the coin silently
    buys = [(t.get("attributes") or {}) for t in rows]
    buys = [a for a in buys if a.get("kind") == "buy" and a.get("tx_from_address")]
    if len(buys) < 40:
        return False, ""
    counts = {}
    for a in buys:
        w = a["tx_from_address"]
        counts[w] = counts.get(w, 0) + 1
    top5 = sum(sorted(counts.values(), reverse=True)[:5]) / len(buys)
    wallets = len(counts)
    if wallets <= 12 or top5 >= 0.70:
        return True, (f"{wallets} wallets made {len(buys)} recent buys, "
                      f"top 5 = {top5:.0%}")
    return False, ""
