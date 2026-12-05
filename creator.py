"""
Developer intelligence (Solana): who created a token, and what is their record?

  python creator.py MINT_ADDRESS     check one token (prints details)
  python creator.py --recent         check the most recent alerted tokens in tokens.db
"""
import collections
import json
import os
import sqlite3
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("HELIUS_API_KEY")
RPC_URL = f"https://mainnet.helius-rpc.com/?api-key={API_KEY}"
API_URL = "https://api.helius.xyz/v0"
MAX_PAGES = 6          # 6 x 1000 transactions looked through to find the token's first one


def rpc(method, params):
    r = requests.post(RPC_URL, json={"jsonrpc": "2.0", "id": "dev", "method": method,
                                     "params": params}, timeout=25)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        err = data["error"]
        raise RuntimeError(f"{method}: {err.get('code')} {str(err.get('message'))[:160]}")
    return data.get("result")


def first_signature(address, max_pages=MAX_PAGES):
    """Oldest transaction we can reach for an address. Returns (entry, reached_start)."""
    before = None
    oldest = None
    for _ in range(max_pages):
        opts = {"limit": 1000}
        if before:
            opts["before"] = before
        res = rpc("getSignaturesForAddress", [address, opts])
        if not res:
            return oldest, True
        oldest = res[-1]
        if len(res) < 1000:
            return oldest, True
        before = res[-1]["signature"]
    return oldest, False


def fee_payer(signature):
    tx = rpc("getTransaction", [signature, {"encoding": "jsonParsed",
                                            "maxSupportedTransactionVersion": 1}])
    if not tx:
        return None
    keys = tx["transaction"]["message"]["accountKeys"]
    first = keys[0]
    return first["pubkey"] if isinstance(first, dict) else first


def wallet_history(wallet):
    """Number of transactions seen (up to 1000) and when the first one was."""
    res = rpc("getSignaturesForAddress", [wallet, {"limit": 1000}]) or []
    times = [x.get("blockTime") for x in res if x.get("blockTime")]
    full = len(res) < 1000
    return {
        "tx_seen": len(res),
        "first_tx": min(times) if (times and full) else None,
        "last_24h": sum(1 for t in times if t > time.time() - 86400),
        "last_7d": sum(1 for t in times if t > time.time() - 7 * 86400),
        "full_history": full,
    }


def holding_pct(wallet, mint):
    try:
        supply = float(rpc("getTokenSupply", [mint])["value"]["uiAmount"] or 0)
        res = rpc("getTokenAccountsByOwner", [wallet, {"mint": mint}, {"encoding": "jsonParsed"}])
        held = sum(float(a["account"]["data"]["parsed"]["info"]["tokenAmount"]["uiAmount"] or 0)
                   for a in (res or {}).get("value", []))
        return (held / supply * 100) if supply else None
    except Exception:
        return None


def enhanced_types(wallet, limit=100):
    """What kinds of transactions this wallet made recently (Helius parsed view)."""
    try:
        r = requests.get(f"{API_URL}/addresses/{wallet}/transactions",
                         params={"api-key": API_KEY, "limit": limit}, timeout=25)
        if r.status_code != 200:
            return {"_status": r.status_code}
        txs = r.json()
        c = collections.Counter(f"{t.get('source')}/{t.get('type')}" for t in txs)
        return dict(c)
    except Exception as e:
        return {"_error": type(e).__name__}


PUMP_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"


def pump_creator(mint, debug=None):
    """Pump.fun keeps the creator's address on the token's bonding-curve account."""
    import base64
    from solders.pubkey import Pubkey
    curve, _ = Pubkey.find_program_address(
        [b"bonding-curve", bytes(Pubkey.from_string(mint))], Pubkey.from_string(PUMP_PROGRAM))
    res = rpc("getAccountInfo", [str(curve), {"encoding": "base64"}])
    value = (res or {}).get("value")
    if not value:
        if debug is not None:
            debug["curve_account"] = "not found"
        return None
    raw = base64.b64decode(value["data"][0])
    if debug is not None:
        debug["curve_account_bytes"] = len(raw)
    if len(raw) < 81:
        return None
    return str(Pubkey.from_bytes(raw[49:81]))


def inspect(mint):
    out = {"mint": mint}
    creator = None
    if mint.endswith("pump"):
        try:
            creator = pump_creator(mint, out)
            out["creator_method"] = "pump.fun bonding curve"
        except Exception as e:
            out["pump_creator_error"] = f"{type(e).__name__}: {str(e)[:120]}"
    if not creator:
        first, reached = first_signature(mint)
        if not first:
            out["error"] = "no transactions found for the token"
            return out
        out["token_first_tx_reached"] = reached
        if not reached:
            out["error"] = "token too busy to trace its first transaction"
            return out
        creator = fee_payer(first["signature"])
        out["creator_method"] = "first transaction"
    out["creator"] = creator
    if not creator:
        return out
    h = wallet_history(creator)
    out["creator_tx_seen"] = h["tx_seen"]
    out["creator_last_24h"] = h["last_24h"]
    out["creator_last_7d"] = h["last_7d"]
    if h["first_tx"]:
        out["creator_wallet_age_h"] = round((time.time() - h["first_tx"]) / 3600, 1)
    out["creator_holds_pct"] = holding_pct(creator, mint)
    types = enhanced_types(creator)
    out["creates_recent"] = types.get("PUMP_FUN/CREATE", 0)
    out["creator_recent_tx_types"] = dict(sorted(types.items(), key=lambda kv: -kv[1])[:6])
    return out


def score_creator(info):
    """Turns the raw facts into (risk_to_add, short_note). Unknown facts add nothing."""
    if not info.get("creator"):
        return 0, ""
    add = 0
    bits = []
    age = info.get("creator_wallet_age_h")
    if age is not None:
        if age < 24:
            add += 20
            bits.append(f"wallet only {age:.0f}h old")
        elif age < 72:
            add += 10
            bits.append(f"wallet {age:.0f}h old")
        else:
            bits.append("wallet is older")
    holds = info.get("creator_holds_pct")
    if holds is not None:
        if holds < 0.5:
            add += 10
            bits.append(f"holds {holds:.2f}% of supply (has sold)")
        else:
            bits.append(f"still holds {holds:.1f}%")
    creates = info.get("creates_recent") or 0
    if creates >= 6:
        add += 30
        bits.append(f"launched {creates} tokens recently")
    elif creates >= 3:
        add += 15
        bits.append(f"launched {creates} tokens recently")
    return add, "Creator: " + ", ".join(bits) if bits else ""


def dev_check(mint):
    """Never raises. Returns {'risk_add', 'note', 'info'}."""
    try:
        info = inspect(mint)
    except Exception as e:
        print("Creator check failed:", type(e).__name__)
        return {"risk_add": 0, "note": "", "info": {}}
    add, note = score_creator(info)
    return {"risk_add": add, "note": note, "info": info}


def log_dev(db, chain, pool, symbol, dv, now):
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS creator_checks (
            chain TEXT, pool TEXT, symbol TEXT, ts REAL, creator TEXT, wallet_age_h REAL,
            holds_pct REAL, creates INTEGER, risk_add INTEGER, note TEXT,
            PRIMARY KEY (chain, pool))""")
        i = dv.get("info") or {}
        db.execute("INSERT OR REPLACE INTO creator_checks VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (chain, pool, symbol, now, i.get("creator"), i.get("creator_wallet_age_h"),
                    i.get("creator_holds_pct"), i.get("creates_recent"), dv["risk_add"], dv["note"]))
        db.commit()
    except Exception as e:
        print("creator log failed:", type(e).__name__)


def cached_dev(db, chain, pool, now, max_age=3 * 3600):
    try:
        r = db.execute("SELECT risk_add, note, ts FROM creator_checks WHERE chain=? AND pool=?",
                       (chain, pool)).fetchone()
    except Exception:
        return None
    if r and now - r[2] < max_age:
        return {"risk_add": r[0], "note": r[1], "info": {}}
    return None


if __name__ == "__main__":
    if not API_KEY:
        raise SystemExit("no HELIUS_API_KEY")
    if len(sys.argv) > 1 and sys.argv[1] == "--recent":
        db = sqlite3.connect("tokens.db")
        rows = db.execute("SELECT symbol, token, sent_at FROM momentum_alerts WHERE chain='solana' "
                          "ORDER BY sent_at DESC LIMIT 6").fetchall()
        for symbol, token, _ in rows:
            print("=====", symbol)
            try:
                res = dev_check(token)
                print(json.dumps(res["info"], indent=1))
                print("-> risk to add:", res["risk_add"], "|", res["note"])
            except Exception as e:
                print("failed:", type(e).__name__, str(e)[:300])
    else:
        res = dev_check(sys.argv[1])
        print(json.dumps(res["info"], indent=1))
        print("-> risk to add:", res["risk_add"], "|", res["note"])
