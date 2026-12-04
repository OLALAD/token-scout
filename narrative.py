"""
Narrative module: finds what is trending right now (free sources) and
checks token names against it.
"""
import re
import sqlite3
import time
import xml.etree.ElementTree as ET

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 token-scout"}
CACHE_SECONDS = 15 * 60
MIN_LEN = 4

_cache = {"at": 0.0, "trends": {}}


def normalize(text):
    text = (text or "").lower().replace("_", " ")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _fetch(url):
    for _ in range(2):
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            if r.status_code == 200:
                return r
        except Exception:
            pass
        time.sleep(1)
    return None


def google_trends(geo):
    r = _fetch(f"https://trends.google.com/trending/rss?geo={geo}")
    if not r:
        return []
    try:
        root = ET.fromstring(r.content)
    except ET.ParseError:
        return []
    return [i.findtext("title") for i in root.iter("item") if i.findtext("title")]


def wikipedia_top():
    for days_back in (1, 2):
        t = time.gmtime(time.time() - days_back * 86400)
        url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
               f"en.wikipedia/all-access/{t.tm_year}/{t.tm_mon:02d}/{t.tm_mday:02d}")
        r = _fetch(url)
        if not r:
            continue
        try:
            articles = r.json()["items"][0]["articles"]
        except (ValueError, KeyError, IndexError):
            continue
        out = []
        for a in articles[:100]:
            title = a.get("article", "")
            if ":" in title or title in ("Main_Page", "-"):
                continue
            out.append(title.replace("_", " "))
        return out
    return []


def coingecko_trending():
    r = _fetch("https://api.coingecko.com/api/v3/search/trending")
    if not r:
        return []
    try:
        data = r.json()
    except ValueError:
        return []
    out = []
    for c in data.get("coins", []):
        name = (c.get("item") or {}).get("name")
        if name:
            out.append(name)
    for cat in data.get("categories", []):
        if cat.get("name"):
            out.append(cat["name"])
    return out


def mastodon_tags():
    r = _fetch("https://mastodon.social/api/v1/trends/tags")
    if not r:
        return []
    try:
        return [t["name"] for t in r.json() if t.get("name")]
    except (ValueError, TypeError, KeyError):
        return []


def get_trends():
    """Trending keywords per source. Refreshed every 15 minutes."""
    if time.time() - _cache["at"] < CACHE_SECONDS and _cache["trends"]:
        return _cache["trends"]
    raw = {
        "google": google_trends("US") + google_trends("GB") + google_trends("NG"),
        "wikipedia": wikipedia_top(),
        "mastodon": mastodon_tags(),
        "coingecko": coingecko_trending(),
    }
    trends = {}
    for source, words in raw.items():
        cleaned = [normalize(w) for w in words]
        trends[source] = [w for w in cleaned if len(w) >= MIN_LEN]
    if any(trends.values()):
        _cache.update(at=time.time(), trends=trends)
        return trends
    return _cache["trends"] or trends


def match_token(name, symbol):
    """Returns a list of (source, keyword) the token matches."""
    name_n = normalize(name)
    text = f" {name_n} "
    sym = normalize(symbol)
    hits = []
    for source, keywords in get_trends().items():
        for kw in keywords:
            if (f" {kw} " in text
                    or kw == sym
                    or (len(name_n) >= 6 and f" {name_n} " in f" {kw} ")):
                hits.append((source, kw))
                break
    return hits


if __name__ == "__main__":
    trends = get_trends()
    for source, kws in trends.items():
        print(f"{source}: {len(kws)} keywords, for example {kws[:5]}")

    db = sqlite3.connect("tokens.db", timeout=30)
    rows = db.execute(
        "SELECT name, symbol FROM tokens ORDER BY discovered_at DESC LIMIT 3000"
    ).fetchall()
    found = 0
    for name, symbol in rows:
        hits = match_token(name, symbol)
        if hits:
            found += 1
            print(f"MATCH: {name} (${symbol}) -> {hits}")
    print(f"\nChecked {len(rows)} saved tokens, {found} matched a trend.")