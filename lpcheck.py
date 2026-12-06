"""Who holds the liquidity (LP) tokens of a PumpSwap pool?  Experiment on our alerted Solana pools."""
import base64, os, sqlite3, struct, sys
import requests
from dotenv import load_dotenv
load_dotenv()
KEY = os.getenv("HELIUS_API_KEY")
RPC = f"https://mainnet.helius-rpc.com/?api-key={KEY}"
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = B58[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s
def rpc(m, p):
    r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1, "method": m, "params": p}, timeout=20)
    return r.json().get("result")
def on_curve(pk):
    try:
        from solders.pubkey import Pubkey
        return Pubkey.from_string(pk).is_on_curve()
    except Exception as e:
        return "?"
def inspect(pool):
    acc = rpc("getAccountInfo", [pool, {"encoding": "base64"}])
    if not acc or not acc.get("value"):
        return {"error": "no account"}
    raw = base64.b64decode(acc["value"]["data"][0]); owner = acc["value"]["owner"]
    if len(raw) < 211:
        return {"error": f"unexpected size {len(raw)} owner {owner}"}
    creator = b58(raw[11:43]); lp_mint = b58(raw[107:139]); lp_supply = struct.unpack("<Q", raw[203:211])[0]
    out = {"owner": owner[:8], "creator": creator[:10], "creator_on_curve": on_curve(creator), "lp_supply_field": lp_supply}
    sup = rpc("getTokenSupply", [lp_mint])
    out["lp_mint_supply"] = (sup or {}).get("value", {}).get("uiAmountString")
    big = rpc("getTokenLargestAccounts", [lp_mint])
    holders = []
    for h in ((big or {}).get("value") or [])[:3]:
        ai = rpc("getAccountInfo", [h["address"], {"encoding": "jsonParsed"}])
        try: who = ai["value"]["data"]["parsed"]["info"]["owner"][:10]
        except Exception: who = "?"
        holders.append((who, h.get("uiAmountString")))
    out["lp_top_holders"] = holders
    return out
db = sqlite3.connect("tokens.db")
for sym, pool, sent in db.execute("SELECT symbol, pool, sent_at FROM momentum_alerts WHERE chain='solana' ORDER BY sent_at"):
    print(sym, pool[:10], inspect(pool))
