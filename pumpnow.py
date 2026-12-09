"""pumpnow.py (read-only): Solana pump.fun-style coins (address ends 'pump') that are trending now, with full contract address, socials, and whether our scanner's age/24h rules would let them through."""
import requests, time
H = {"Accept": "application/json;version=20230302"}
addrs = []
for page in (1, 2):
    for url in ("https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?page=%d&duration=1h" % page,
                "https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?page=%d&duration=6h" % page):
        try:
            r = requests.get(url, headers=H, timeout=25)
            if r.status_code != 200: print("gecko", r.status_code, url[-30:]); time.sleep(8); continue
            for d in r.json()["data"]:
                t = d["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
                if t not in addrs: addrs.append(t)
        except Exception as e: print("gecko failed", type(e).__name__)
        time.sleep(8)
print(len(addrs), "trending tokens;", sum(1 for a in addrs if a.endswith("pump")), "end in 'pump'")
rows = []
for i in range(0, len(addrs), 30):
    part = addrs[i:i+30]
    try: js = requests.get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(part), timeout=30).json()
    except Exception as e: print("dex failed", type(e).__name__); continue
    best = {}
    for p in js if isinstance(js, list) else []:
        a = p["baseToken"]["address"]
        if a not in best or (p.get("liquidity") or {}).get("usd", 0) > (best[a].get("liquidity") or {}).get("usd", 0): best[a] = p
    rows += list(best.values())
out = []
for p in rows:
    a = p["baseToken"]["address"]; liq = (p.get("liquidity") or {}).get("usd") or 0; mc = p.get("marketCap") or p.get("fdv") or 0
    pc = p.get("priceChange") or {}; tx = (p.get("txns") or {}).get("h1") or {}
    age = (time.time() * 1000 - (p.get("pairCreatedAt") or 0)) / 3.6e6
    info = p.get("info") or {}
    soc = [s["type"] for s in info.get("socials", [])] + (["website"] if info.get("websites") else [])
    if liq < 10000 or mc < 20000 or (pc.get("h1") or 0) <= 0: continue
    out.append((pc.get("h1") or 0, p["baseToken"]["symbol"], p["baseToken"]["name"], a, mc, liq, pc, tx, age, soc, a.endswith("pump")))
out.sort(reverse=True)
print(len(out), "gaining now (1h up, liq>=10k, mcap>=20k):\n")
for h1, sym, name, a, mc, liq, pc, tx, age, soc, pump in out[:14]:
    ok = []
    if age < 2: ok.append("TOO YOUNG for our scanner")
    if (pc.get("h24") or 0) < 100: ok.append("24h under +100% (our rule skips)")
    print(f"{sym[:12]} ({name[:24]}) {'[pump.fun]' if pump else ''}")
    print(f"  mcap ${mc/1000:.0f}k | liq ${liq/1000:.0f}k | age {age:.1f}h | 1h {h1:+.0f}% 6h {pc.get('h6') or 0:+.0f}% 24h {pc.get('h24') or 0:+.0f}% | 1h buys {tx.get('buys')} sells {tx.get('sells')}")
    print(f"  socials: {', '.join(soc) if soc else 'none listed'} | {'; '.join(ok) if ok else 'would pass our age/24h rules'}")
    print(f"  CA: {a}")
