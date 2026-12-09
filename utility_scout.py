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
        out.append(dict(sym=(c.get("symbol") or "?").upper(), name=c.get("name") or "", mc=c.get("market_cap") or 0,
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


def line(c):
    return (f"{c['sym']:8} {money(c['mc']):>7} mc | 24h {pct(c['d1']):>5} 7d {pct(c['d7']):>5} 30d {pct(c['d30']):>5} | "
            f"vol {money(c['vol'])} | ATH {pct(c['ath'])}")


def build():
    want, ids = find_categories()
    parts = ["UTILITY WATCH " + time.strftime("%Y-%m-%d") + " (research only, not financial advice)"]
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
        title = f"== {key} ({', '.join(cat_ids)}, {len(uniq)} coins) =="
        if key == "Exchange tokens":
            moved = [c for c in uniq if c["mc"] >= 100e6 and ((c["d1"] is not None and abs(c["d1"]) >= 8) or (c["d7"] is not None and abs(c["d7"]) >= 15))]
            moved = sorted(moved, key=lambda c: -abs(c["d7"] or 0))[:5]
            parts.append(title + "\nUnusual moves only (24h 8%+ or 7d 15%+):\n" + ("\n".join(line(c) for c in moved) if moved else "none today"))
        elif key == "Quantum":
            top = trending(uniq, 10e6, 500e3)[:4]
            parts.append(title + "\nSmall category, thin liquidity. Many 'quantum' coins on DEXes are copycats that die fast; only coins with a real listing and volume are shown.\n" + ("\n".join(line(c) for c in top) if top else "nothing passes today"))
        else:
            top = trending(uniq, 20e6, 1e6)[:5]
            parts.append(title + "\nRising over 7 days with real volume (market cap $20M+, volume $1M+):\n" + ("\n".join(line(c) for c in top) if top else "nothing passes today"))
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
