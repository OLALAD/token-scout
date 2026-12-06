"""honeypot.is (free, no key) for Ethereum / Base / BNB coins: can it be sold, and what are the taxes?
No answer (404, slow, down) means 'no opinion' and the alert goes ahead as before."""
import time
import requests

CHAIN_ID = {"eth": 1, "bsc": 56, "base": 8453}
MAX_TAX = 30            # percent buy or sell tax above this = block
_cache = {}


def honeypot_check(network, token):
    """Returns (block, note)."""
    key = (network, token)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    result = (False, "")
    try:
        r = requests.get("https://api.honeypot.is/v2/IsHoneypot",
                         params={"address": token, "chainID": CHAIN_ID[network]}, timeout=20)
        if r.status_code == 200:
            d = r.json()
            hp = d.get("honeypotResult") or {}
            sim = d.get("simulationResult") or {}
            buy, sell = sim.get("buyTax"), sim.get("sellTax")
            note = f"honeypot.is: buy tax {buy}%, sell tax {sell}%"
            bad = bool(hp.get("isHoneypot")) or (sell or 0) > MAX_TAX or (buy or 0) > MAX_TAX
            result = (bad, note + (" (HONEYPOT or very high tax)" if bad else ""))
    except Exception as e:
        print("honeypot.is failed:", type(e).__name__)
    _cache[key] = (time.time(), result)
    return result
