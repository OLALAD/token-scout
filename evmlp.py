"""How often does GoPlus tell us who holds the liquidity tokens (locked / burned / held by a wallet)?
Looks at today's trending pools on Base, BNB and Ethereum."""
import os, time, requests
GT = "https://api.geckoterminal.com/api/v2"
H = {"Accept": "application/json;version=20230302"}
CID = {"eth": 1, "bsc": 56, "base": 8453}
DEAD = {"0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}
for net in ("bsc", "eth"):
    r = requests.get(f"{GT}/networks/{net}/trending_pools", headers=H, params={"duration": "6h"}, timeout=25)
    time.sleep(8)
    if r.status_code != 200:
        print(net, "trending status", r.status_code); continue
    rows = []
    for p in r.json().get("data", [])[:8]:
        a = p["attributes"]
        tok = ((p.get("relationships") or {}).get("base_token") or {}).get("data", {}).get("id", "").split("_")[-1]
        rows.append((a.get("name"), tok, a.get("reserve_in_usd"), a.get("pool_created_at")))
    have = 0
    print(f"=== {net}: {len(rows)} pools")
    for name, tok, liq, created in rows:
        try:
            g = requests.get(f"https://api.gopluslabs.io/api/v1/token_security/{CID[net]}", params={"contract_addresses": tok}, timeout=20).json()
            info = (g.get("result") or {}).get(tok.lower()) or {}
            if not info:
                print(f"     (goplus code {g.get('code')} msg {g.get('message')} keys {list((g.get('result') or {}).keys())[:2]} asked {tok[:12]})")
        except Exception as e:
            print(f"  {name[:22]:22} goplus failed {type(e).__name__}"); continue
        if not info:
            print(f"  {name[:22]:22} liq {float(liq or 0):>10,.0f} | GoPlus: NO DATA"); continue
        lps = info.get("lp_holders") or []
        locked = 0.0
        for h in lps:
            if str(h.get("is_locked")) == "1" or (h.get("address") or "").lower() in DEAD:
                locked += float(h.get("percent") or 0)
        have += bool(lps)
        print(f"  {name[:22]:22} liq {float(liq or 0):>10,.0f} | lp holders {len(lps)} locked/burned {locked*100:5.1f}% | honeypot {info.get('is_honeypot')} sell tax {info.get('sell_tax')} owner% {info.get('owner_percent')} creator% {info.get('creator_percent')} mintable {info.get('is_mintable')} hidden_owner {info.get('hidden_owner')} proxy {info.get('is_proxy')}")
        time.sleep(3)
    print(f"  -> LP data available for {have} of {len(rows)}")
