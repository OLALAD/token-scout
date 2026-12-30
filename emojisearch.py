"""emojisearch.py (read-only): DexScreener search for coins whose NAME or SYMBOL contains an emoji, ranked by 1h gain."""
import re, time, requests
EMO = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2705\u274C\u2764]")
Q = ["🔥", "🚀", "💎", "🐸", "🐶", "🐱", "🎄", "🎅", "💩", "🌙", "🦍", "🐂", "🐻", "👑", "💰", "🤖", "🧠", "⚡", "🌈", "🍀", "🦄", "🎉", "👻", "🐕", "😂", "💀"]
seen = {}; hits_by_q = {}
for q in Q:
    try: ps = requests.get("https://api.dexscreener.com/latest/dex/search", params={"q": q}, timeout=20).json().get("pairs") or []
    except Exception: ps = []
    for p in ps:
        b = p.get("baseToken") or {}
        if p.get("chainId") not in ("solana", "ethereum", "bsc", "base"): continue
        if not EMO.search((b.get("name") or "") + (b.get("symbol") or "")): continue
        key = (p["chainId"], p["pairAddress"])
        if key not in seen: seen[key] = p; hits_by_q[q] = hits_by_q.get(q, 0) + 1
    time.sleep(0.3)
print("emoji queries:", len(Q), "| coins with an emoji in name/symbol:", len(seen), "| hits per emoji:", hits_by_q)
rows = []
for (ch, pa), p in seen.items():
    liq = float((p.get("liquidity") or {}).get("usd") or 0); fdv = float(p.get("fdv") or 0)
    pc = p.get("priceChange") or {}; tx = (p.get("txns") or {}).get("h1") or {}
    age = (time.time() - p["pairCreatedAt"] / 1000) / 3600 if p.get("pairCreatedAt") else None
    rows.append((float(pc.get("h1") or 0), ch, p["baseToken"]["name"], p["baseToken"]["symbol"], fdv, liq, age, pc, tx, p["baseToken"]["address"]))
rows = [r for r in rows if r[5] >= 5000]
rows.sort(reverse=True)
print(f"with liquidity >= $5k: {len(rows)}\n")
for h1, ch, name, sym, fdv, liq, age, pc, tx, addr in rows[:15]:
    print(f"{ch:8} {name[:26]:26} ({sym[:14]}) mcap ${fdv:>11,.0f} liq ${liq:>9,.0f} age {('%.1fh' % age) if age is not None else '?':>7} | 1h {h1:+6.0f}% 6h {float(pc.get('h6') or 0):+7.0f}% 24h {float(pc.get('h24') or 0):+8.0f}% | 1h trades {tx.get('buys')}/{tx.get('sells')}")
    print(f"         {addr}")
