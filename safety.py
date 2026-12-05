"""
Token safety checks (Solana), free:
  1. Mint / freeze authority and Token-2022 extensions (can the creator print more, freeze you, or take tokens?)
  2. Sellability: ask Jupiter for a quote to buy a little and sell it straight back. If there is no route
     back, or most of the money disappears, the token is a trap or carries a heavy hidden tax.

  python safety.py MINT_ADDRESS        check one token (prints details)
  python safety.py --recent            check the most recent Solana alerts in tokens.db
"""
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
SOL = "So11111111111111111111111111111111111111112"
JUP_URLS = ["https://lite-api.jup.ag/swap/v1/quote", "https://quote-api.jup.ag/v6/quote"]
TEST_LAMPORTS = 100_000_000      # 0.1 SOL
DANGEROUS_EXT = {"permanentDelegate": "creator can take tokens from any holder",
                 "transferHook": "custom code runs on every transfer",
                 "nonTransferable": "token cannot be transferred",
                 "defaultAccountState": "new accounts may start frozen"}


def rpc(method, params):
    r = requests.post(RPC_URL, json={"jsonrpc": "2.0", "id": "s", "method": method, "params": params},
                      timeout=25)
    r.raise_for_status()
    data = r.json()
    if "error" in data:
        raise RuntimeError(f"{method}: {str(data['error'].get('message'))[:120]}")
    return data.get("result")


def authority_check(mint):
    res = rpc("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
    value = (res or {}).get("value")
    if not value:
        return {"error": "mint account not found"}
    data = value.get("data")
    if not isinstance(data, dict):
        return {"error": "mint account could not be read"}
    info = (data.get("parsed") or {}).get("info") or {}
    exts = [e.get("extension") for e in (info.get("extensions") or [])]
    fee = None
    for e in info.get("extensions") or []:
        if e.get("extension") == "transferFeeConfig":
            newer = (e.get("state") or {}).get("newerTransferFee") or {}
            fee = newer.get("transferFeeBasisPoints")
    return {"mint_authority": info.get("mintAuthority"), "freeze_authority": info.get("freezeAuthority"),
            "extensions": exts, "transfer_fee_bps": fee, "decimals": info.get("decimals")}


def jup_quote(inp, out, amount):
    last = None
    for url in JUP_URLS:
        try:
            r = requests.get(url, params={"inputMint": inp, "outputMint": out, "amount": str(amount),
                                          "slippageBps": 1000}, timeout=20)
        except Exception as e:
            last = {"error": type(e).__name__}
            continue
        if r.status_code == 200:
            return r.json()
        try:
            body = r.json()
        except Exception:
            body = {}
        last = {"error": body.get("errorCode") or body.get("error") or f"http {r.status_code}",
                "status": r.status_code}
        if r.status_code in (400, 404):      # a real answer: no route
            return last
    return last or {"error": "unreachable"}


def sell_check(mint):
    buy = jup_quote(SOL, mint, TEST_LAMPORTS)
    if "outAmount" not in buy:
        return {"status": "unknown", "detail": f"no buy quote ({buy.get('error')})"}
    tokens = int(buy["outAmount"])
    sell = jup_quote(mint, SOL, tokens)
    if "outAmount" not in sell:
        return {"status": "cannot_sell", "detail": f"no sell route ({sell.get('error')})"}
    back = int(sell["outAmount"])
    loss = (1 - back / TEST_LAMPORTS) * 100
    return {"status": "ok", "round_trip_loss_pct": round(loss, 1)}


def safety_check(mint):
    """Never raises. Returns {'risk_add', 'block', 'note', 'info'}."""
    info = {"mint": mint}
    add, block, bits = 0, False, []
    try:
        a = authority_check(mint)
        info["authority"] = a
        if "error" not in a:
            if a.get("mint_authority"):
                add += 30
                bits.append("mint authority NOT revoked (more tokens can be created)")
            if a.get("freeze_authority"):
                add += 25
                bits.append("freeze authority NOT revoked (holders can be frozen)")
            for ext in a.get("extensions") or []:
                if ext in DANGEROUS_EXT:
                    block = True
                    bits.append(f"token extension '{ext}': {DANGEROUS_EXT[ext]}")
            fee = a.get("transfer_fee_bps")
            if fee and fee >= 500:
                add += 20
                bits.append(f"transfer fee {fee / 100:.0f}% on every transfer")
            if not bits:
                bits.append("mint and freeze authority revoked")
    except Exception as e:
        info["authority_error"] = f"{type(e).__name__}: {str(e)[:100]}"
    try:
        s = sell_check(mint)
        info["sell"] = s
        if s["status"] == "cannot_sell":
            block = True
            bits.append("NO SELL ROUTE found (possible honeypot)")
        elif s["status"] == "ok":
            loss = s["round_trip_loss_pct"]
            if loss >= 50:
                block = True
                bits.append(f"buy-then-sell test loses {loss:.0f}% (hidden tax or trap)")
            elif loss >= 25:
                add += 20
                bits.append(f"buy-then-sell test loses {loss:.0f}%")
            else:
                bits.append(f"sell test OK (round trip cost {loss:.0f}%)")
    except Exception as e:
        info["sell_error"] = f"{type(e).__name__}: {str(e)[:100]}"
    note = ("Safety: " + "; ".join(bits)) if bits else ""
    return {"risk_add": add, "block": block, "note": note, "info": info}


def log_safety(db, chain, pool, symbol, sc, now):
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS safety_checks (
            chain TEXT, pool TEXT, symbol TEXT, ts REAL, risk_add INTEGER, blocked INTEGER, note TEXT,
            PRIMARY KEY (chain, pool))""")
        db.execute("INSERT OR REPLACE INTO safety_checks VALUES (?,?,?,?,?,?,?)",
                   (chain, pool, symbol, now, sc["risk_add"], int(sc["block"]), sc["note"]))
        db.commit()
    except Exception as e:
        print("safety log failed:", type(e).__name__)


def cached_safety(db, chain, pool, now, max_age=3 * 3600):
    try:
        r = db.execute("SELECT risk_add, blocked, note, ts FROM safety_checks WHERE chain=? AND pool=?",
                       (chain, pool)).fetchone()
    except Exception:
        return None
    if r and now - r[3] < max_age:
        return {"risk_add": r[0], "block": bool(r[1]), "note": r[2], "info": {}}
    return None


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--recent":
        db = sqlite3.connect("tokens.db")
        rows = db.execute("SELECT symbol, token FROM momentum_alerts WHERE chain='solana' "
                          "ORDER BY sent_at DESC LIMIT 6").fetchall()
        mints = rows
    else:
        mints = [("arg", m) for m in sys.argv[1:]]
    for sym, mint in mints:
        print("=====", sym, mint)
        res = safety_check(mint)
        print(json.dumps(res["info"], indent=1))
        print("-> risk to add:", res["risk_add"], "| block:", res["block"], "|", res["note"])
