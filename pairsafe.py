"""pairsafe.py (read-only): safety facts for the two quiet ETH movers."""
import requests
POOLS = ["0x4905703100aa12cb3502a188dd10be3b3b7f34f84f5581b11eb3626522104a5b", "0x2a8ab2e774f7f29104fe586df42dafec775f2ca266236330acdda5fe43a1ae72"]
for pool in POOLS:
    try:
        p = (requests.get(f"https://api.dexscreener.com/latest/dex/pairs/ethereum/{pool}", timeout=20).json().get("pairs") or [None])[0]
        if not p: print(pool[:12], "no pair data"); continue
        b = p["baseToken"]["address"]
        print("==", p["baseToken"]["symbol"], b, "| mcap", p.get("fdv"), "liq", (p.get("liquidity") or {}).get("usd"), "| 1h", (p.get("priceChange") or {}).get("h1"), "| site/social:", bool((p.get("info") or {}).get("websites")), bool((p.get("info") or {}).get("socials")))
        d = ((requests.get("https://api.gopluslabs.io/api/v1/token_security/1", params={"contract_addresses": b}, timeout=25).json().get("result") or {}).get(b.lower()) or {})
        print("   honeypot", d.get("is_honeypot"), "| OWNER CHANGE BALANCE", d.get("owner_change_balance"), "| MINTABLE", d.get("is_mintable"), "| hidden owner", d.get("hidden_owner"), "| proxy", d.get("is_proxy"), "| open source", d.get("is_open_source"), "| tax", d.get("buy_tax"), d.get("sell_tax"), "| holders", d.get("holder_count"), "| creator%", d.get("creator_percent"), "| owner", d.get("owner_address"))
        print("   LP:", [(x.get("address", "")[:10], round(float(x.get("percent") or 0), 2), x.get("is_locked")) for x in (d.get("lp_holders") or [])[:3]])
    except Exception as e: print("err", type(e).__name__, e)
