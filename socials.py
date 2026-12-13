import requests, json
CA = "0xc39F6805bAEc6907A436f34CACD8c143EB702D60"
d = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{CA}", timeout=25).json().get("pairs") or []
for p in d[:2]:
    print("pair", p["pairAddress"], "| info:", json.dumps(p.get("info"))[:600] if p.get("info") else "NO socials/website registered on DexScreener")
    print("   labels:", p.get("labels"), "| boosts:", p.get("boosts"))
