import time

import requests

GT = "https://api.geckoterminal.com/api/v2"
HEADERS = {"Accept": "application/json;version=20230302"}
MIN_LIQ = 2000
_cache = {}


def _search(network, symbol):
    key = (network, symbol.lower())
    if key in _cache and time.time() - _cache[key][0] < 1800:
        return _cache[key][1]
    found = {}
    try:
        r = requests.get(f"{GT}/search/pools",
                         params={"query": symbol, "network": network},
                         headers=HEADERS, timeout=20)
        if r.status_code == 200:
            for p in r.json().get("data", []):
                a = p.get("attributes") or {}
                name = (a.get("name") or "").split(" / ")[0].strip().lower()
                if name != symbol.lower():
                    continue
                try:
                    addr = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
                except (KeyError, TypeError, IndexError):
                    continue
                try:
                    liq = float(a.get("reserve_in_usd") or 0)
                except ValueError:
                    liq = 0
                if liq >= MIN_LIQ:
                    found[addr.lower()] = max(liq, found.get(addr.lower(), 0))
        else:
            print("(duplicate-name check status:", r.status_code, ")")
    except Exception as e:
        print("(duplicate-name check failed:", type(e).__name__, ")")
    _cache[key] = (time.time(), found)
    time.sleep(8)
    return found


def same_symbol_count(network, symbol, token):
    found = _search(network, symbol)
    return len([a for a in found if a != token.lower()])


def larger_same_symbol(network, symbol, token, my_liq):
    found = _search(network, symbol)
    others = {a: l for a, l in found.items() if a != token.lower()}
    if len(others) < 3:
        return 0
    return len([a for a, l in others.items() if l > my_liq])
