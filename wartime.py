"""wartime.py (read-only): has the WARTIME creator sold? GoPlus creator/holders + recent pool trades by the creator wallet."""
import requests, time
P = "0x70030a864c2050405da651d650fdcad901244c7305347c73807f10471b2b35b0"
H = {"Accept": "application/json;version=20230302"}
d = requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/pools/{P}", params={"include": "base_token"}, headers=H, timeout=25).json()
a = (d.get("data") or {}).get("attributes") or {}
tok = (((d.get("data") or {}).get("relationships") or {}).get("base_token") or {}).get("data", {}).get("id", "").replace("eth_", "")
print("pool", a.get("name"), "| token", tok, "| mcap", a.get("fdv_usd"), "| liq", a.get("reserve_in_usd"), "| created", a.get("pool_created_at"), "| 1h", (a.get("price_change_percentage") or {}).get("h1"), "| tx1h", (a.get("transactions") or {}).get("h1"))
r = (requests.get("https://api.gopluslabs.io/api/v1/token_security/1", params={"contract_addresses": tok}, timeout=25).json().get("result") or {}).get(tok.lower()) or {}
if not r: print("no GoPlus data"); raise SystemExit
cr = (r.get("creator_address") or "").lower()
print(f"GoPlus: honeypot {r.get('is_honeypot')} | buy/sell tax {r.get('buy_tax')}/{r.get('sell_tax')} | owner {r.get('owner_address')} | creator {cr} holds {float(r.get('creator_percent') or 0)*100:.2f}% (balance {r.get('creator_balance')}) | holders {r.get('holder_count')} | mintable {r.get('is_mintable')} | open source {r.get('is_open_source')} | lp locked/burned: {[ (h.get('tag') or h.get('address','')[:8], round(float(h.get('percent') or 0)*100,1), h.get('is_locked')) for h in (r.get('lp_holders') or [])[:3]]}")
for i, h in enumerate((r.get("holders") or [])[:8], 1): print(f"  {i}. {h.get('address')} {float(h.get('percent') or 0)*100:.2f}% contract {h.get('is_contract')} tag {h.get('tag') or '-'}")
# recent pool trades (GeckoTerminal returns the last ~300) by the creator or owner wallet
wallets = {cr, (r.get("owner_address") or "").lower()} - {""}
try:
    tr = requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/pools/{P}/trades", headers=H, timeout=25).json().get("data") or []
except Exception as e: tr = []; print("trades failed", type(e).__name__)
mine = [t["attributes"] for t in tr if (t["attributes"].get("tx_from_address") or "").lower() in wallets]
sells = [t for t in mine if t.get("kind") == "sell"]
print(f"recent trades checked: {len(tr)} | by creator/owner wallets: {len(mine)} (sells {len(sells)}, buys {len(mine) - len(sells)})")
for t in mine[:6]: print("  ", t.get("kind"), t.get("block_timestamp"), "usd", t.get("volume_in_usd"))
