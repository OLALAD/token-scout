"""thesis.py: "Thesis check" lines for alert and watch messages. DISPLAY ONLY, never blocks or scores.
Free data only (DexScreener): does the coin list a website / X / Telegram / description, and does a bigger token use the same name?"""
import time
from urllib.parse import quote
import requests

_cache = {}
DS = {"solana": "solana", "eth": "ethereum", "bsc": "bsc", "base": "base"}

def lines(network, token, symbol, fdv):
    key = (network, token)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 1800:
        return hit[1]
    out = []
    xl = (f"X search (tap to open, newest first): contract https://x.com/search?q={quote(token)}&f=live"
          + (f" | cashtag https://x.com/search?q={quote('$' + symbol.strip())}&f=live" if (symbol or "").strip() else ""))
    try:
        pairs = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{token}", timeout=15).json().get("pairs") or []
        webs, socs, desc = [], [], ""
        for p in pairs:
            i = p.get("info") or {}
            for w in i.get("websites") or []:
                if w.get("url") and w["url"] not in webs: webs.append(w["url"])
            for s in i.get("socials") or []:
                if s.get("url") and (s.get("type"), s["url"]) not in socs: socs.append((s.get("type"), s["url"]))
            desc = desc or (i.get("description") or "")
        if webs or socs:
            parts = [f"website {webs[0]}"] if webs else []
            parts += [f"{t or 'link'} {u}" for t, u in socs[:3]]
            out.append("Thesis check: " + " | ".join(parts) + ". Open them: does the project say what the coin is for, and is the account real (age, followers, history)?")
            if desc: out.append("Coin description: " + desc[:160])
        else:
            out.append("Thesis check: NO website, X or Telegram listed. Nothing says what this coin is for, so this is momentum only. Find out who made it and where the hype started before buying.")
        sym = (symbol or "").strip().upper()
        if sym:
            res = requests.get("https://api.dexscreener.com/latest/dex/search", params={"q": sym}, timeout=15).json().get("pairs") or []
            same = {}
            for p in res:
                b = p.get("baseToken") or {}
                if p.get("chainId") != DS.get(network) or (b.get("symbol") or "").upper() != sym or b.get("address", "").lower() == token.lower(): continue
                liq = float((p.get("liquidity") or {}).get("usd") or 0)
                if liq < 1000: continue
                m = float(p.get("fdv") or 0)
                if b["address"] not in same or m > same[b["address"]]: same[b["address"]] = m
            bigger = [m for m in same.values() if m > max(3 * (fdv or 0), 500_000)]
            if bigger: out.append(f"Same name as a BIGGER token on this chain (about ${max(bigger):,.0f} market cap). Check you have the right contract: copies of popular names are common.")
            elif len(same) >= 3: out.append(f"{len(same)} other tokens with the same symbol trade on this chain: a name flood. Make sure this is the contract you meant.")
    except Exception as e:
        print("thesis lines failed:", type(e).__name__)
        return [xl]
    out.append(xl)
    _cache[key] = (time.time(), out)
    return out
