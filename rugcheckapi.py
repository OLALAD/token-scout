"""RugCheck (free public API, no key). Used for ONE signal: the creator has rugged tokens before.
If the service is slow or down we return 'no opinion' and the alert goes ahead as before."""
import time
import requests

_cache = {}


def creator_rug_history(mint):
    """Returns (True, text) if RugCheck flags the creator's history of rugged tokens, else (False, text)."""
    hit = _cache.get(mint)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    result = (False, "RugCheck unavailable")
    for attempt in range(2):
        try:
            r = requests.get(f"https://api.rugcheck.xyz/v1/tokens/{mint}/report", timeout=15)
            if r.status_code == 200:
                d = r.json()
                names = [str(x.get("name") or "") for x in (d.get("risks") or [])]
                bad = [n for n in names if "creator" in n.lower() and "rug" in n.lower()]
                result = (bool(bad), f"RugCheck score {d.get('score_normalised')}" + (": " + "; ".join(bad) if bad else ""))
                break
            print("rugcheck status", r.status_code, "attempt", attempt + 1)
        except Exception as e:
            print("rugcheck failed:", type(e).__name__, "attempt", attempt + 1)
        time.sleep(3)
    _cache[mint] = (time.time(), result)
    return result
