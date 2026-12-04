import os
import sqlite3
import time

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("HELIUS_API_KEY")
RPC_URL = f"https://mainnet.helius-rpc.com/?api-key={API_KEY}"

MIN_HOLDERS = 25      # fewer real holders than this = not a real crowd yet
MAX_TOP1_PCT = 10     # one wallet holding more than this % of supply = warning
MAX_TOP5_PCT = 30     # top 5 wallets together holding more than this % of supply
CACHE_SECONDS = 300

_cache = {}


def get_balances(mint):
    """Returns {wallet: amount} for every wallet holding this token."""
    owners = {}
    for page in range(1, 4):
        payload = {
            "jsonrpc": "2.0",
            "id": "holders",
            "method": "getTokenAccounts",
            "params": {"mint": mint, "limit": 1000, "page": page},
        }
        r = requests.post(RPC_URL, json=payload, timeout=20)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise RuntimeError("Helius returned an error")
        accounts = (data.get("result") or {}).get("token_accounts") or []
        for a in accounts:
            amount = int(a.get("amount") or 0)
            if amount > 0:
                owners[a["owner"]] = owners.get(a["owner"], 0) + amount
        if len(accounts) < 1000:
            break
    return owners


def evaluate(mint):
    """Returns (ok, reason_if_not_ok, summary)."""
    if not API_KEY:
        return True, "", "Holder check unavailable (no Helius key)"
    try:
        owners = get_balances(mint)
    except Exception as e:
        # only the error type is printed, so the key in the URL is never shown
        print("Holder check failed:", type(e).__name__)
        return True, "", "Holder check unavailable"

    balances = sorted(owners.values(), reverse=True)
    total = sum(balances)
    if total == 0:
        return False, "no holders found", ""

    # On Pump.fun the biggest holder is usually the bonding curve itself.
    rest = balances[1:] if balances[0] > 0.5 * total else balances
    holders = len(rest)
    top1 = rest[0] / total * 100 if rest else 0
    top5 = sum(rest[:5]) / total * 100
    summary = (f"Holders: {holders}, top wallet {top1:.1f}% of supply, "
               f"top 5 wallets {top5:.1f}%")

    if holders < MIN_HOLDERS:
        return False, f"only {holders} holders", summary
    if top1 > MAX_TOP1_PCT:
        return False, f"top wallet holds {top1:.1f}%", summary
    if top5 > MAX_TOP5_PCT:
        return False, f"top 5 wallets hold {top5:.1f}%", summary
    return True, "", summary


def check_holders(mint):
    now = time.time()
    cached = _cache.get(mint)
    if cached and now - cached[0] < CACHE_SECONDS:
        return cached[1]
    result = evaluate(mint)
    _cache[mint] = (now, result)
    return result


if __name__ == "__main__":
    db = sqlite3.connect("tokens.db", timeout=30)
    rows = db.execute(
        "SELECT mint, name FROM tokens WHERE platform = 'pump' "
        "ORDER BY discovered_at DESC LIMIT 5 OFFSET 20"
    ).fetchall()
    for mint, name in rows:
        print(name, "->", check_holders(mint))