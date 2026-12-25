"""jellyinfo.py (read-only): socials, website, boost/profile info DexScreener has for one token."""
import requests
CA = "FYgaJcuqXyL7RWdpgUHcxc2Lx74hDUyhuvEAAMv8pump"
ps = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{CA}", timeout=25).json().get("pairs") or []
seen = set()
for p in ps:
    i = p.get("info") or {}
    key = (str(i.get("websites")), str(i.get("socials")))
    if key in seen or not i: continue
    seen.add(key); print("INFO:", p["dexId"], "| websites", [w.get("url") for w in i.get("websites") or []], "| socials", [(s.get("type"), s.get("url")) for s in i.get("socials") or []], "| header" if i.get("header") else "", "| desc:", (i.get("description") or "")[:300] if "description" in i else "-")
print("pairs with info:", sum(1 for p in ps if p.get("info")), "of", len(ps))
b = requests.get(f"https://api.dexscreener.com/token-profiles/latest/v1", timeout=25)
r = requests.get(f"https://api.dexscreener.com/orders/v1/solana/{CA}", timeout=25)
print("paid orders on DexScreener:", r.status_code, str(r.json())[:300] if r.status_code == 200 else "")
p0 = max(ps, key=lambda x: float((x.get("liquidity") or {}).get("usd") or 0))
print("token name:", p0["baseToken"]["name"], "| labels:", p0.get("labels"))
