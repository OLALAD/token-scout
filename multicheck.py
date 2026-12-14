"""multicheck.py (read-only): safety check of several ETH pools: token address, GoPlus, creator/owner holdings, top holders, LP lock, creator/owner trades in the pool."""
import requests, time
H = {"Accept": "application/json;version=20230302"}
POOLS = ["0xf2ff82fbee5f2c12f35a8de9ddf80ec4e881914ebbef967abca8efbeb8d2ca99", "0xd59ebbfa5454febe80b027e0b989cab8b2ed7a6e", "0x96aa5e97f226c866e2aeb6fc0051df983b0189060eb111a7a9a02f02f3643e44"]
for P in POOLS:
    print("\n=====", P[:14])
    try:
        d = requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/pools/{P}", params={"include": "base_token"}, headers=H, timeout=25).json()
    except Exception as e: print("gt failed", type(e).__name__); continue
    a = (d.get("data") or {}).get("attributes") or {}
    tok = (((d.get("data") or {}).get("relationships") or {}).get("base_token") or {}).get("data", {}).get("id", "").replace("eth_", "")
    print(f"{a.get('name')} | token {tok} | mcap {a.get('fdv_usd')} | liq {a.get('reserve_in_usd')} | created {a.get('pool_created_at')} | dex {((d.get('data') or {}).get('relationships') or {}).get('dex', {}).get('data', {}).get('id')}")
    time.sleep(3)
    r = (requests.get("https://api.gopluslabs.io/api/v1/token_security/1", params={"contract_addresses": tok}, timeout=25).json().get("result") or {}).get(tok.lower()) or {}
    if not r: print("  no GoPlus data (new or unsupported pool type)"); continue
    cr = (r.get("creator_address") or "").lower(); ow = (r.get("owner_address") or "").lower()
    print(f"  honeypot {r.get('is_honeypot')} | tax {r.get('buy_tax')}/{r.get('sell_tax')} | open source {r.get('is_open_source')} | mintable {r.get('is_mintable')} | proxy {r.get('is_proxy')} | hidden owner {r.get('hidden_owner')} | blacklist {r.get('is_blacklisted')} | cannot sell all {r.get('cannot_sell_all')} | holders {r.get('holder_count')}")
    print(f"  creator {cr} holds {float(r.get('creator_percent') or 0)*100:.2f}% | owner {ow or None} holds {float(r.get('owner_percent') or 0)*100:.2f}%")
    for i, h in enumerate((r.get("holders") or [])[:6], 1): print(f"   {i}. {h.get('address')[:12]}… {float(h.get('percent') or 0)*100:5.2f}% contract {h.get('is_contract')} {h.get('tag') or ''}")
    for h in (r.get("lp_holders") or [])[:3]: print(f"   LP {h.get('address')[:12]}… {float(h.get('percent') or 0)*100:.1f}% locked {h.get('is_locked')} {h.get('tag') or ''}")
    try:
        tr = requests.get(f"https://api.geckoterminal.com/api/v2/networks/eth/pools/{P}/trades", headers=H, timeout=25).json().get("data") or []
        wl = {cr, ow} - {"", "0x0000000000000000000000000000000000000000"}
        mine = [t["attributes"] for t in tr if (t["attributes"].get("tx_from_address") or "").lower() in wl]
        print(f"  recent trades {len(tr)}; by creator/owner: {len(mine)} (sells {sum(1 for t in mine if t.get('kind') == 'sell')})")
    except Exception as e: print("  trades failed")
    time.sleep(3)
