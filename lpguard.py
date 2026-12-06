"""Solana PumpSwap pools: who created the pool?
A graduated Pump.fun coin has its pool created by Pump.fun's own program (an address that is not a wallet),
and the liquidity tokens are burned. If an ordinary WALLET created the pool, that wallet holds the liquidity
tokens and can pull the liquidity at any time. No answer (other DEX, RPC error) means 'no opinion'."""
import base64
import os
import requests
from dotenv import load_dotenv

load_dotenv()
KEY = os.getenv("HELIUS_API_KEY")
RPC = f"https://mainnet.helius-rpc.com/?api-key={KEY}"
PUMPSWAP = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_cache = {}


def _b58(b):
    n = int.from_bytes(b, "big")
    s = ""
    while n:
        n, r = divmod(n, 58)
        s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def wallet_made_pool(pool):
    """Returns (True, note) if an ordinary wallet created this PumpSwap pool (liquidity not locked)."""
    if pool in _cache:
        return _cache[pool]
    result = (False, "")
    try:
        r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": "getAccountInfo",
                                     "params": [pool, {"encoding": "base64"}]}, timeout=15)
        v = (r.json().get("result") or {}).get("value")
        if v and v.get("owner") == PUMPSWAP:
            raw = base64.b64decode(v["data"][0])
            if len(raw) >= 43:
                creator = _b58(raw[11:43])
                from solders.pubkey import Pubkey
                if Pubkey.from_string(creator).is_on_curve():
                    result = (True, f"pool made by a normal wallet ({creator[:6]}...), liquidity not locked")
                else:
                    result = (False, "liquidity locked by Pump.fun (pool made by Pump.fun graduation)")
    except Exception as e:
        print("lp guard failed:", type(e).__name__)
    _cache[pool] = result
    return result
