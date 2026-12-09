"""
utility_scout.py: a once-a-day research digest of utility coins (AI, gaming, exchange tokens, quantum).
Completely separate from the memecoin scanner: no database, no shared rules. Research only, not financial advice.
Data: CoinGecko free API (rate limited, so we call it slowly).
"""
import html, os, sys, time
import requests

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT = os.getenv("TELEGRAM_CHAT_ID")
API = "https://api.coingecko.com/api/v3"
GAP = 8            # seconds between calls (free tier allows only a few per minute)
H = {"Accept": "application/json", "User-Agent": "token-scout-utility"}


def get(path, **params):
    for attempt in range(4):
        try:
            r = requests.get(API + path, params=params, headers=H, timeout=30)
            if r.status_code == 200:
                time.sleep(GAP)
                return r.json()
            print("coingecko", path, "status", r.status_code, "attempt", attempt + 1, flush=True)
        except Exception as e:
            print("coingecko failed:", type(e).__name__, "attempt", attempt + 1, flush=True)
        time.sleep(20 * (attempt + 1))
    return None


def find_categories():
    cats = get("/coins/categories/list") or []
    ids = {c["category_id"]: c["name"] for c in cats}
    want = {}
    # exact ids first, then keyword matches
    for key, ids_try, words in (
        ("AI", ["artificial-intelligence"], ["artificial intelligence"]),
        ("Gaming", ["gaming"], ["gaming"]),
        ("Exchange tokens", ["exchange-based-tokens"], ["exchange-based", "exchange based"]),
        ("Quantum", [], ["quantum"]),
    ):
        found = [i for i in ids_try if i in ids]
        if not found:
            found = [i for i, n in ids.items() if any(w in n.lower() or w in i for w in words)]
        want[key] = found[:2]
    return want, ids


def pct(x):
    return "n/a" if x is None else f"{x:+.0f}%"


def money(x):
    if x is None: return "n/a"
    for div, s in ((1e9, "B"), (1e6, "M"), (1e3, "k")):
        if x >= div: return f"${x/div:.1f}{s}"
    return f"${x:.0f}"


def markets(cat):
    rows = get("/coins/markets", vs_currency="usd", category=cat, order="market_cap_desc",
               per_page=100, page=1, price_change_percentage="24h,7d,30d") or []
    out = []
    for c in rows:
        out.append(dict(id=c.get("id"), sym=(c.get("symbol") or "?").upper(), name=c.get("name") or "", mc=c.get("market_cap") or 0,
                        vol=c.get("total_volume") or 0, p=c.get("current_price"), ath=c.get("ath_change_percentage"),
                        d1=c.get("price_change_percentage_24h_in_currency"), d7=c.get("price_change_percentage_7d_in_currency"),
                        d30=c.get("price_change_percentage_30d_in_currency")))
    return out


def trending(rows, min_mc, min_vol):
    """Rising over 7 days with real volume, not already parabolic."""
    good = []
    for c in rows:
        if c["mc"] < min_mc or c["vol"] < min_vol or c["d7"] is None: continue
        ratio = c["vol"] / c["mc"] if c["mc"] else 0
        if c["d7"] >= 5 and (c["d1"] is None or c["d1"] >= -5) and ratio >= 0.03 and (c["d30"] is None or c["d30"] < 300):
            good.append((c["d7"], c))
    return [c for _, c in sorted(good, key=lambda t: -t[0])]


def trending_now():
    """CoinGecko's own 'what people are searching for right now' list (coins and categories)."""
    js = get("/search/trending") or {}
    coins = {(c.get("item") or {}).get("id") for c in js.get("coins", [])}
    cats = [(c.get("name"), c.get("market_cap_1h_change")) for c in js.get("categories", [])]
    return coins, cats


def category_strength():
    """Market-cap change of whole themes over 24h, so we can see which story the market is rewarding."""
    out = {}
    for c in get("/coins/categories") or []:
        out[c.get("id")] = (c.get("market_cap_change_24h"), c.get("volume_24h"), c.get("market_cap"))
    return out


def volume_spike(coin_id):
    """Today's 24h volume vs the average of the 7 days before it (None if unknown)."""
    js = get(f"/coins/{coin_id}/market_chart", vs_currency="usd", days=9, interval="daily") if coin_id else None
    vols = [v[1] for v in (js or {}).get("total_volumes", []) if v and v[1]]
    if len(vols) < 6:
        return None
    base = sum(vols[-8:-1]) / len(vols[-8:-1])
    return vols[-1] / base if base else None


def attention(c, trending_ids):
    bits = []
    if c.get("id") in trending_ids:
        bits.append("TRENDING on CoinGecko")
    sp = volume_spike(c.get("id"))
    if sp is not None and sp >= 1.5:
        bits.append(f"volume {sp:.1f}x its 7-day average")
    elif sp is not None and sp <= 0.6:
        bits.append(f"volume only {sp:.1f}x its 7-day average (fading)")
    return ("   -> " + "; ".join(bits)) if bits else ""


def line(c):
    return (f"{c['sym']:8} {money(c['mc']):>7} mc | 24h {pct(c['d1']):>5} 7d {pct(c['d7']):>5} 30d {pct(c['d30']):>5} | "
            f"vol {money(c['vol'])} | ATH {pct(c['ath'])}")


def build():
    want, ids = find_categories()
    trend_ids, trend_cats = trending_now()
    strength = category_strength()
    parts = ["UTILITY WATCH " + time.strftime("%Y-%m-%d") + " (research only, not financial advice)"]
    if trend_cats:
        parts.append("Themes trending on CoinGecko right now: " + ", ".join(f"{n} ({pct(ch)} 1h)" for n, ch in trend_cats[:5]))
    for key, cat_ids in want.items():
        if not cat_ids:
            parts.append(f"{key}: category not found on CoinGecko today"); continue
        rows = []
        for cid in cat_ids:
            rows += markets(cid)
        seen, uniq = set(), []
        for c in rows:
            if c["sym"] + c["name"] in seen: continue
            seen.add(c["sym"] + c["name"]); uniq.append(c)
        st = [strength.get(i) for i in cat_ids if strength.get(i)]
        theme = f" | theme market cap {pct(st[0][0])} (24h), volume {money(st[0][1])}" if st else ""
        title = f"== {key} ({len(uniq)} coins){theme} =="
        if key == "Exchange tokens":
            moved = [c for c in uniq if c["mc"] >= 100e6 and ((c["d1"] is not None and abs(c["d1"]) >= 8) or (c["d7"] is not None and abs(c["d7"]) >= 15))]
            moved = sorted(moved, key=lambda c: -abs(c["d7"] or 0))[:5]
            parts.append(title + "\nUnusual moves only (24h 8%+ or 7d 15%+):\n" + ("\n".join(line(c) + attention(c, trend_ids) for c in moved) if moved else "none today"))
        elif key == "Quantum":
            top = trending(uniq, 10e6, 500e3)[:4]
            parts.append(title + "\nSmall category, thin liquidity. Many 'quantum' coins on DEXes are copycats that die fast; only coins with a real listing and volume are shown.\n" + ("\n".join(line(c) + attention(c, trend_ids) for c in top) if top else "nothing passes today"))
        else:
            top = trending(uniq, 20e6, 1e6)[:5]
            parts.append(title + "\nRising over 7 days with real volume (market cap $20M+, volume $1M+):\n" + ("\n".join(line(c) + attention(c, trend_ids) for c in top) if top else "nothing passes today"))
    parts.append("Always check the project, the chart and the unlock schedule yourself before acting.")
    return "\n\n".join(parts)[:3900]


body = build()
print(body, flush=True)
if not TOKEN or not CHAT:
    raise SystemExit("no Telegram settings")
r = None
for attempt in range(4):
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                          data={"chat_id": CHAT, "parse_mode": "HTML", "text": "<pre>" + html.escape(body) + "</pre>"}, timeout=20)
        if r.status_code == 200: break
        print("telegram status", r.status_code, "attempt", attempt + 1)
    except Exception as e:
        print("telegram send failed:", type(e).__name__, "attempt", attempt + 1)
    time.sleep(5)
if r is None or r.status_code != 200:
    raise SystemExit("telegram not delivered")
print("telegram: 200")
