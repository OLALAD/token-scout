"""
Momentum scanner: looks for tokens that have survived their first hour and are
still gaining momentum, at any market cap, on Solana, Base, BNB Chain and
Ethereum. Uses free GeckoTerminal trending lists, then filters, scores,
checks safety and sends Telegram alerts. Every candidate is logged so results
can be measured later.
"""
from shadow import shadow_log
import calendar
from dupes import same_symbol_count, larger_same_symbol
from nearmiss import log_near_miss
from candidates import log_candidate
import os
import re
import sqlite3
import time
from collections import Counter

import requests
import gtlimit
from dotenv import load_dotenv

import holders
from narrative import match_token

load_dotenv()

DB_FILE = "tokens.db"
GT = "https://api.geckoterminal.com/api/v2"
GT_HEADERS = {"Accept": "application/json;version=20230302"}
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

NETWORKS = {"solana": None, "base": 8453, "bsc": 56, "eth": 1}   # name -> chain id
SCAN_NETWORKS = ["solana", "bsc", "eth", "base"]   # Dec 30: Base back as a WATCH-ONLY test (see BASE_TEST_WATCH_ONLY). Earlier: Base dropped Dec 11: 54 coins seen, 1 passed, 0 alerts and 0 watch in all records (it stays in NETWORKS so old Base records keep working)
DEX_SLUG = {"solana": "solana", "base": "base", "bsc": "bsc", "eth": "ethereum"}
CHAIN_LABEL = {"solana": "Solana", "base": "Base", "bsc": "BNB Chain",
               "eth": "Ethereum"}
DURATIONS = ("1h", "6h")

CYCLE_EVERY = 45         # seconds between cycles (was 300: with faster scans a run now fits about two)
CALL_GAP = 1             # extra pause (GeckoTerminal spacing across all jobs is done by gtlimit)

# --- which tokens are considered at all ---
MIN_AGE_HOURS = 1
_eth_active_last = 0.0
SOL_MIN_AGE_HOURS = 6    # Dec 18: despite the name, now the minimum age on ALL chains (alerts and watches)
MAX_AGE_DAYS = 30
MIN_MCAP = 20_000
MAX_MCAP = 50_000_000
ALERT_MAX_MCAP = 5_000_000   # above this a coin is a watch-only (Dec 24)
MIN_LIQUIDITY = 15_000
QUOTES = {"SOL", "WSOL", "WETH", "ETH", "WBNB", "BNB", "USDC", "USDT", "USDBC", "DAI", "FDUSD"}; STABLES = {"USDC", "USDT", "USDBC", "DAI", "FDUSD"}

# --- activity and crowd quality, last hour ---
MIN_TRADES_1H = 40
MIN_BUYERS_1H = 25
MIN_BUY_RATIO = 0.50
MIN_DIVERSITY = 0.20     # unique buyers divided by number of buys
MIN_AVG_TRADE = 3.0      # dollars per trade, filters dust-spam volume

# --- momentum ---
MIN_CHANGE_1H = 5        # percent
MAX_CHANGE_24H = 1000    # percent, above this = overextended or a data glitch

MIN_SCORE = 60
MAX_RISK = 60
BORDER_RISK = 45  # above this is the borderline band: extra conditions apply
REALERT_AFTER = 12 * 3600

db = sqlite3.connect(DB_FILE, timeout=120)
db.execute("PRAGMA journal_mode=WAL")
db.execute("PRAGMA busy_timeout=120000")
db.execute(
    """CREATE TABLE IF NOT EXISTS momentum_log (
        chain TEXT, pool TEXT, symbol TEXT, ts REAL, score REAL, risk REAL,
        price_usd REAL, fdv REAL, liquidity REAL
    )"""
)
db.execute(
    """CREATE TABLE IF NOT EXISTS momentum_alerts (
        chain TEXT, pool TEXT, symbol TEXT, token TEXT, sent_at REAL,
        score REAL, risk REAL, price_usd REAL, fdv REAL
    )"""
)
db.commit()

_security_cache = {}


def clamp(x):
    return max(0.0, min(1.0, x))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def get_json(url, params=None):
    # Dec 11: the trending lists are what every scan depends on, so they get more retries (a chain with no list = a chain not scanned)
    for attempt in range(6 if "trending_pools" in url else 3):
        try:
            if "geckoterminal" in url:
                gtlimit.wait()
            r = requests.get(url, headers=GT_HEADERS, params=params, timeout=20)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:
                print("GeckoTerminal rate limit reached, backing off...")
                gtlimit.penalize(gtlimit.backoff(r, attempt))
            else:
                print("GeckoTerminal status:", r.status_code)
        except Exception as e:
            print("Request failed:", type(e).__name__)
        time.sleep(2 ** attempt)
    return None


def send_telegram(text):
    if not BOT_TOKEN or not CHAT_ID:
        return None  # not configured
    for attempt in range(3):
        try:
            r = requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": CHAT_ID, "text": text,
                      "disable_web_page_preview": True},
                timeout=15,
            )
            if r.ok:
                return True
            print("Telegram error:", r.status_code)
        except Exception as e:
            # only the error type is printed, so the bot token is never shown
            print("Telegram send failed:", type(e).__name__)
        time.sleep(2 ** attempt)
    return False


# ---------------------------------------------------------------- safety
def solana_holder_check(mint):
    """The largest holder is assumed to be the liquidity pool and is ignored."""
    try:
        owners = holders.get_balances(mint)
    except Exception as e:
        print("Holder check failed:", type(e).__name__)
        return True, "", "Holder check unavailable"
    balances = sorted(owners.values(), reverse=True)
    total = sum(balances)
    if total == 0:
        return False, "no holders found", ""
    rest = balances[1:]
    n = len(rest)
    top1 = rest[0] / total * 100 if rest else 0
    top5 = sum(rest[:5]) / total * 100
    top10 = sum(rest[:10]) / total * 100
    top20 = sum(rest[:20]) / total * 100
    try:
        db.execute("CREATE TABLE IF NOT EXISTS holder_stats (mint TEXT, ts REAL, holders INTEGER, "
                   "top1 REAL, top5 REAL, top10 REAL, top20 REAL)")
        db.execute("INSERT INTO holder_stats VALUES (?,?,?,?,?,?,?)",
                   (mint, time.time(), n, top1, top5, top10, top20))
        db.commit()
    except Exception as e:
        print("holder stats not saved:", type(e).__name__)
    summary = (f"Holders: {n}, top wallet {top1:.1f}% of supply, "
               f"top 5 wallets {top5:.1f}%, top 20 {top20:.1f}% (liquidity pool excluded)")
    if n < 100:
        return False, f"only {n} holders", summary
    if top1 > 10:
        return False, f"top wallet holds {top1:.1f}%", summary
    if top5 > 30:
        return False, f"top 5 wallets hold {top5:.1f}%", summary
    return True, "", summary


_lp_locked = {}      # (network, token) -> share of the liquidity tokens that is locked or burned (0..1), or None


def evm_security_check(network, token):
    info = {}
    try:
        for attempt in range(4):
            r = requests.get(
                f"https://api.gopluslabs.io/api/v1/token_security/{NETWORKS[network]}",
                params={"contract_addresses": token}, timeout=20)
            r.raise_for_status()
            body = r.json()
            info = (body.get("result") or {}).get(token.lower()) or {}
            if info or body.get("code") != 4029:      # 4029 = GoPlus says "too many requests", try again
                break
            time.sleep(3 + 3 * attempt)
    except Exception as e:
        print("Security check failed:", type(e).__name__)
        return True, "", "Security check unavailable"
    if not info:
        return True, "", "Security data not available for this token"
    lps = info.get("lp_holders") or []
    if lps:
        dead = {"0x0000000000000000000000000000000000000000", "0x000000000000000000000000000000000000dead"}
        _lp_locked[(network, token.lower())] = sum(
            num(h.get("percent")) for h in lps
            if str(h.get("is_locked")) == "1" or (h.get("address") or "").lower() in dead)
    else:
        _lp_locked[(network, token.lower())] = None

    buy_tax = num(info.get("buy_tax"))
    sell_tax = num(info.get("sell_tax"))
    holder_count = int(num(info.get("holder_count")))
    honeypot = "yes" if info.get("is_honeypot") == "1" else "no"
    verified = "verified" if info.get("is_open_source") == "1" else "NOT verified"
    # Dec 12: onchain line (display + log only, never blocks): share of supply held by the top wallets (pools/locks excluded),
    # and what the creator and owner wallets still hold (GoPlus returns these in the same call, no extra cost).
    onchain = ""
    try:
        hl = [h for h in (info.get("holders") or []) if str(h.get("is_contract")) != "1" and str(h.get("is_locked")) != "1"]
        top10 = sum(num(h.get("percent")) for h in hl[:10]) * 100
        top1 = (num(hl[0].get("percent")) * 100) if hl else 0
        cr = num(info.get("creator_percent")) * 100
        ow = num(info.get("owner_percent")) * 100
        onchain = f", top 10 wallets {top10:.0f}% (biggest {top1:.0f}%), creator holds {cr:.1f}%, owner holds {ow:.1f}%"
        db.execute("CREATE TABLE IF NOT EXISTS onchain_log (chain TEXT, token TEXT, ts REAL, top10 REAL, top1 REAL, creator REAL, owner REAL)")
        db.execute("INSERT INTO onchain_log VALUES (?,?,?,?,?,?,?)", (network, token.lower(), time.time(), top10, top1, cr, ow))
        db.commit()
    except Exception as e:
        print("onchain line failed:", type(e).__name__)
    summary = (f"Security: honeypot {honeypot}, buy tax {buy_tax * 100:.0f}%, "
               f"sell tax {sell_tax * 100:.0f}%, contract {verified}, "
               f"holders {holder_count}" + onchain)

    # Dec 15 (after GOAT/TWO): owner able to change holder balances = hard block; mintable = loud warning in the message
    if str(info.get("owner_change_balance")) == "1":
        return False, "owner can change holder balances", summary
    if str(info.get("is_mintable")) == "1":
        summary += " | WARNING: owner can mint new tokens"
    if info.get("is_honeypot") == "1":
        return False, "honeypot", summary
    if info.get("cannot_sell_all") == "1":
        return False, "cannot sell all tokens", summary
    if sell_tax > 0.10 or buy_tax > 0.10:
        return False, (f"high tax (buy {buy_tax * 100:.0f}%, "
                       f"sell {sell_tax * 100:.0f}%)"), summary
    if holder_count and holder_count < 100:
        return False, f"only {holder_count} holders", summary
    return True, "", summary


def security_check(network, token):
    key = (network, token.lower())
    cached = _security_cache.get(key)
    if cached and time.time() - cached[0] < 900:
        return cached[1]
    if network == "solana":
        result = solana_holder_check(token)
    else:
        result = evm_security_check(network, token)
    _security_cache[key] = (time.time(), result)
    return result


# ---------------------------------------------------------------- scoring
EVM_WATCH_ONLY = {"eth", "bsc", "base", "solana"}   # on these chains the overextended cap (24h above +1000%) sends a HIGH RISK WATCH instead of blocking (all chains since Dec 10)
WATCH_MAX_RISK = 85       # risk 61-85 is sent as a HIGH RISK WATCH instead of being blocked (since Dec 10); above 85 stays blocked
WATCH_PER_HOUR = 8
GLITCH_CHANGE_24H = 200000    # above this the number is almost certainly a data glitch


def young_lane_ok(a, age_h):
    """Lane B (Dec 10 backtest): Solana coin 15-60 min old at $600k-$2M mcap, up +100..250% in 1h. Sent only as a labelled watch."""
    if age_h < 0.25:
        return None
    fdv = num(a.get("fdv_usd"))
    liq = num(a.get("reserve_in_usd"))
    h1 = num((a.get("price_change_percentage") or {}).get("h1"))
    if 600_000 <= fdv < 2_000_000 and 100 <= h1 < 250:
        return "YOUNG SOLANA"
    # Dec 10: young coin with real liquidity (GUNGUN-type: 30 min old, $135k liquidity, +69% later). Today 20 of 33 coins under 1h
    # were down 50%+ and several had $0 liquidity, so the liquidity bar is what keeps this lane from sending junk.
    # Strengthened Dec 11: liquidity must be real AND below market cap (the liquidity-above-mcap pattern is mostly rugs),
    # strong crowd (buyers, trades, buy share) and volume that is not out of proportion to liquidity (wash-trading sign).
    t = (a.get("transactions") or {}).get("h1") or {}
    buys, sells, buyers = num(t.get("buys")), num(t.get("sells")), num(t.get("buyers"))
    trades = buys + sells
    vol1 = num((a.get("volume_usd") or {}).get("h1"))
    if (liq >= 100_000 and 0.25 <= liq / max(fdv, 1) < 1.0 and 30 <= h1 < 300 and 30_000 <= fdv < 2_000_000
            and buyers >= 80 and trades >= 150 and buys >= 0.55 * trades and vol1 <= 5 * liq):
        return "YOUNG LIQUID"
    return None


def assess(a, allow_overextended=False, network=""):
    """Returns (info, None) if the pool passes the filters, else (None, reason)."""
    name = a.get("name") or "?"
    parts = name.split(" / ")
    symbol = parts[0]
    quote = parts[1].split()[0].upper() if len(parts) > 1 else ""
    if quote not in QUOTES:
        return None, "pair"

    try:
        created = calendar.timegm(
            time.strptime(a["pool_created_at"], "%Y-%m-%dT%H:%M:%SZ"))
    except (KeyError, ValueError, TypeError):
        return None, "age"
    age_h = (time.time() - created) / 3600
    if age_h < SOL_MIN_AGE_HOURS:
        return None, "age"      # Dec 18 (user decision): EVERY chain - alerts and watches need a coin 6h+ old; no young lanes, no 'too young' watches
    young_lane = None
    if age_h < MIN_AGE_HOURS and network and young_lane_ok(a, age_h):
        young_lane = young_lane_ok(a, age_h)
        if young_lane == "YOUNG SOLANA" and network != "solana":
            young_lane = "YOUNG " + {"eth": "ETH", "bsc": "BSC", "base": "BASE"}.get(network, network.upper())   # Dec 11: lanes extended to the other chains
    elif age_h < MIN_AGE_HOURS or age_h > MAX_AGE_DAYS * 24:
        return None, "age"

    fdv = num(a.get("fdv_usd"))
    liq = num(a.get("reserve_in_usd"))
    if not (MIN_MCAP <= fdv <= MAX_MCAP):
        return None, "mcap"
    if liq < (30_000 if quote in STABLES else MIN_LIQUIDITY):
        return None, "liquidity"

    tx = (a.get("transactions") or {}).get("h1") or {}
    buys = int(tx.get("buys") or 0)
    sells = int(tx.get("sells") or 0)
    buyers = int(tx.get("buyers") or 0)
    trades = buys + sells
    vols = a.get("volume_usd") or {}
    vol1 = num(vols.get("h1"))
    vol24 = num(vols.get("h24"))
    pc = a.get("price_change_percentage") or {}
    h1, h6, h24 = num(pc.get("h1")), num(pc.get("h6")), num(pc.get("h24"))

    if trades < MIN_TRADES_1H or buyers < max(40 if quote in STABLES else MIN_BUYERS_1H, min(150, int(fdv / 100000))):
        return None, "activity"
    buy_ratio = buys / trades
    if buy_ratio < MIN_BUY_RATIO:
        return None, "sell pressure"
    diversity = buyers / buys if buys else 0
    if diversity < MIN_DIVERSITY:
        return None, "few wallets"
    if vol1 / trades < MIN_AVG_TRADE:
        return None, "dust trades"
    if h1 < MIN_CHANGE_1H:
        return None, "no momentum"
    overextended = False
    if h24 > MAX_CHANGE_24H:
        if not allow_overextended or h24 > GLITCH_CHANGE_24H:
            return None, "overextended"
        overextended = True

    reasons = []
    momentum = clamp(h1 / 25) * 20 + clamp(h6 / 50) * 15
    reasons.append(f"Price {h1:+.0f}% in 1h, {h6:+.0f}% in 6h, {h24:+.0f}% in 24h")
    sustained = 10 if (h1 > 0 and h6 > 0 and h24 > 0) else 0
    if sustained:
        reasons.append("Rising across all three time windows")

    volume_pts = clamp((vol1 / liq) / 0.5) * 15
    reasons.append(f"1h volume ${vol1:,.0f} ({vol1 / liq * 100:.0f}% of liquidity)")

    avg_hourly = vol24 / 24 if vol24 else 0
    accel = vol1 / avg_hourly if avg_hourly else 0
    accel_pts = clamp((accel - 1) / 2) * 10
    if accel > 1.5:
        reasons.append(f"Volume running {accel:.1f}x its 24h hourly average")

    crowd_pts = clamp(buyers / 100) * 10
    reasons.append(f"{buyers} unique buyers in 1h, {buys} buys / {sells} sells")
    pressure_pts = clamp((buy_ratio - 0.5) / 0.2) * 10
    depth_pts = clamp(liq / 100000) * 10

    score = (momentum + sustained + volume_pts + accel_pts
             + crowd_pts + pressure_pts + depth_pts)

    risk = 30
    if liq and fdv / liq > 50:
        risk += 20
        reasons.append('Warning: market cap is over 50x liquidity, very thin pool')
    if liq and fdv / liq > 10:
        risk += 20
        reasons.append("Warning: liquidity is thin compared with market cap")
    if age_h < 6:
        risk += 20
        reasons.append("Warning: under 6 hours old")
    if h24 > 500:
        risk += 20
        reasons.append(f"Warning: already up {h24:.0f}% in 24h, late entry risk")

    lane = None
    if young_lane:
        lane = young_lane
    elif (2 <= age_h < 24 and 100_000 <= fdv < 1_000_000 and liq / fdv < 0.35
          and 40 <= h1 < 250 and 30 <= buyers < 250):
        lane = "EARLY RUNNER"   # Dec 10 backtest profile A2

    v3 = bool(re.search(r"\d+(\.\d+)?%\s*$", name))      # a fee tier in the pool name means a V3/V4 style pool
    return {
        "v3": v3, "lane": lane, "symbol": symbol, "age_h": age_h, "fdv": fdv, "liq": liq,
        "buys": buys, "sells": sells, "buyers": buyers, "vol1": vol1,
        "h1": h1, "h6": h6, "h24": h24, "overextended": overextended,
        "price": num(a.get("base_token_price_usd")),
        "score": score, "risk": risk, "reasons": reasons,
    }, None


def build_alert(network, pool, token, i):
    if i["age_h"] < 1:
        age = f"{i['age_h'] * 60:.0f} minutes"
    elif i["age_h"] < 48:
        age = f"{i['age_h']:.0f} hours"
    else:
        age = f"{i['age_h'] / 24:.1f} days"
    lines = [
        f"{i.get('label', 'MOMENTUM TOKEN')}: {i['symbol']}",
        f"Chain: {CHAIN_LABEL[network]}",
        f"Market cap: ${i['fdv']:,.0f}",
        f"Liquidity: ${i['liq']:,.0f}",
        f"Age: {age}",
        f"Price change: {i['h1']:+.0f}% 1h | {i['h6']:+.0f}% 6h | {i['h24']:+.0f}% 24h",
        f"1h volume: ${i['vol1']:,.0f} | buys/sells: {i['buys']}/{i['sells']} "
        f"| unique buyers: {i['buyers']}",
        f"Opportunity score: {i['score']}/100",
        f"Risk score: {i['risk']}/100 (higher = riskier)",
        "",
        "Why:",
    ]
    lines += [f" - {r}" for r in i["reasons"]]
    try:
        import thesis   # Dec 25: display-only thesis lines (links, description, same-name tokens)
        tl = thesis.lines(network, token, i["symbol"], i["fdv"])
        if tl: lines += [""] + tl
    except Exception as e:
        print("thesis failed:", type(e).__name__)
    try:   # Dec 28: example exit plan (display only). Levels match the paper test in our reports: sell at +50%, stop at -30%.
        f, lq = float(i["fdv"]), float(i["liq"])
        lines += ["", f"Example exit plan: take profit near ${f * 1.5:,.0f} market cap (+50%). Idea is wrong if market cap falls to ${f * 0.7:,.0f} (-30%) or liquidity drops below ${lq * 0.7:,.0f}. In our results most alerts lose about 40% within 6 hours, so decide your exit before buying. Not advice."]
    except Exception:
        pass
    lines += [
        "",
        f"Contract: {token}",
        f"DexScreener: https://dexscreener.com/{DEX_SLUG[network]}/{pool}",
        "",
        "Momentum can reverse fast. Most tokens fail. Not financial advice.",
    ]
    if "WATCH" in str(i.get("label", "")):
        lines.insert(-1, "WARNING: watch coins are high risk. Passing our checks is not proof of safety: a creator can still rug, mint or burn holders' tokens. Only use money you can afford to lose.")
    return "\n".join(lines)


def log_lag(db, kind, network, pool, symbol, scan_start, t_send, t_done, ok):
    """Remember how long it really took from the start of the scan to the moment Telegram accepted the message."""
    try:
        db.execute("CREATE TABLE IF NOT EXISTS alert_lag (kind TEXT, chain TEXT, pool TEXT, symbol TEXT, scan_start REAL, send_start REAL, send_done REAL, ok INTEGER)")
        db.execute("INSERT INTO alert_lag VALUES (?,?,?,?,?,?,?,?)", (kind, network, pool, symbol, scan_start, t_send, t_done, 1 if ok else 0))
        db.commit()   # release the write lock before any slow web call
    except Exception as e:
        print("lag log failed:", type(e).__name__)


def eth_radar(db):
    """Dec 13: ETH early radar. Records the newest Ethereum pools (GeckoTerminal new_pools, 3 pages) every cycle. Data only: no alerts, no rules.
    Later we look back at the coins that ran (CALYPSO-type) to see what they looked like at 20-60 minutes old."""
    try:
        db.execute("CREATE TABLE IF NOT EXISTS eth_radar (pool TEXT, ts REAL, symbol TEXT, age_h REAL, fdv REAL, liq REAL, h1 REAL, h6 REAL, buys INTEGER, sells INTEGER, buyers INTEGER, vol1 REAL, price REAL)")
        db.execute("CREATE INDEX IF NOT EXISTS eth_radar_pool ON eth_radar (pool, ts)")
        now = time.time()
        last = db.execute("SELECT MAX(ts) FROM eth_radar").fetchone()[0]
        if last and now - last < 450:
            return []      # Dec 14: one radar fetch per run, to save GeckoTerminal calls (2 failed scans in 6h came from rate limits)
        n = 0
        seen_pools = []
        for page in (1, 2, 3):
            data = get_json(f"{GT}/networks/eth/new_pools", {"page": page})
            if not data:
                continue
            for p in data.get("data", []):
                a = p.get("attributes") or {}
                pool = a.get("address")
                liq = num(a.get("reserve_in_usd"))
                if not pool:
                    continue
                seen_pools.append((p, a))
                # Dec 13: keep recording a pool that is already tracked even if its liquidity drops (rug), so rugs show as dead in the review
                if liq < 3000 and not db.execute("SELECT 1 FROM eth_radar WHERE pool=? LIMIT 1", (pool,)).fetchone():
                    continue
                if db.execute("SELECT 1 FROM eth_radar WHERE pool=? AND ts>?", (pool, now - 480)).fetchone():
                    continue
                try:
                    age = (now - calendar.timegm(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
                except Exception:
                    age = -1
                t = (a.get("transactions") or {}).get("h1") or {}
                pc = a.get("price_change_percentage") or {}
                db.execute("INSERT INTO eth_radar VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (pool, now, (a.get("name") or "")[:30], age, num(a.get("fdv_usd")) or num(a.get("market_cap_usd")), liq,
                            num(pc.get("h1")), num(pc.get("h6")), int(num(t.get("buys"))), int(num(t.get("sells"))), int(num(t.get("buyers"))),
                            num((a.get("volume_usd") or {}).get("h1")), num(a.get("base_token_price_usd"))))
                n += 1
        db.commit()
        print(f"[eth radar] {n} new-pool snapshots saved")
        return seen_pools
    except Exception as e:
        print("eth radar failed:", type(e).__name__)
        return []


_vol_last = {}
RADAR_MIN_AGE_H = 6      # Dec 18 (user decision): ETH radar feeds only pass pools that are 6h+ old, same idea as the Solana 6h rule

def pool_age_h(a):
    try:
        return (time.time() - calendar.timegm(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
    except Exception:
        return -1


def bsc_radar(db):
    """Dec 18: BSC early radar, data only (no alerts, no rules). Every ~8 minutes record the newest BNB Chain pools (GeckoTerminal new_pools, 2 pages).
    Test standard (set Dec 18): by Dec 22, 2+ coins seen 30+ min before the scanner, tradeable when first seen, that grew 2x+ - otherwise switched off."""
    try:
        db.execute("CREATE TABLE IF NOT EXISTS bsc_radar (pool TEXT, ts REAL, symbol TEXT, age_h REAL, fdv REAL, liq REAL, h1 REAL, h6 REAL, buys INTEGER, sells INTEGER, buyers INTEGER, vol1 REAL, price REAL)")
        db.execute("CREATE INDEX IF NOT EXISTS bsc_radar_pool ON bsc_radar (pool, ts)")
        now = time.time()
        last = db.execute("SELECT MAX(ts) FROM bsc_radar").fetchone()[0]
        if last and now - last < 450:
            return
        n = 0
        for page in (1, 2):
            data = get_json(f"{GT}/networks/bsc/new_pools", {"page": page})
            if not data:
                continue
            for p in data.get("data", []):
                a = p.get("attributes") or {}
                pool = a.get("address")
                liq = num(a.get("reserve_in_usd"))
                if not pool:
                    continue
                if liq < 3000 and not db.execute("SELECT 1 FROM bsc_radar WHERE pool=? LIMIT 1", (pool,)).fetchone():
                    continue
                if db.execute("SELECT 1 FROM bsc_radar WHERE pool=? AND ts>?", (pool, now - 480)).fetchone():
                    continue
                try:
                    age = (now - calendar.timegm(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
                except Exception:
                    age = -1
                t = (a.get("transactions") or {}).get("h1") or {}
                pc = a.get("price_change_percentage") or {}
                db.execute("INSERT INTO bsc_radar VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (pool, now, (a.get("name") or "")[:30], age, num(a.get("fdv_usd")) or num(a.get("market_cap_usd")), liq,
                            num(pc.get("h1")), num(pc.get("h6")), int(num(t.get("buys"))), int(num(t.get("sells"))), int(num(t.get("buyers"))),
                            num((a.get("volume_usd") or {}).get("h1")), num(a.get("base_token_price_usd"))))
                n += 1
        db.commit()
        print(f"[bsc radar] {n} new-pool snapshots saved")
    except Exception as e:
        print("bsc radar failed:", type(e).__name__)


def sol_radar(db):
    """Dec 14 (Pikku): data only, no alerts. Every ~8 minutes record Solana pools from lists other than the trending list
    (newest pools and top pools by transactions), so we can later measure how much earlier than the trending list we could have seen the coins that ran."""
    try:
        db.execute("CREATE TABLE IF NOT EXISTS sol_radar (pool TEXT, ts REAL, symbol TEXT, age_h REAL, fdv REAL, liq REAL, h1 REAL, h6 REAL, buys INTEGER, sells INTEGER, buyers INTEGER, vol1 REAL, price REAL, src TEXT)")
        db.execute("CREATE INDEX IF NOT EXISTS sol_radar_pool ON sol_radar (pool, ts)")
        now = time.time()
        last = db.execute("SELECT MAX(ts) FROM sol_radar").fetchone()[0]
        if last and now - last < 450:
            return
        n = 0
        for src, path, params in (("new", "new_pools", {"page": 1}),
                                  ("tx", "pools", {"page": 1, "sort": "h24_tx_count_desc"})):
            data = get_json(f"{GT}/networks/solana/{path}", params)
            if not data:
                continue
            for p in data.get("data", []):
                a = p.get("attributes") or {}
                pool = a.get("address")
                liq = num(a.get("reserve_in_usd"))
                if not pool or liq < 3000:
                    continue
                try:
                    age = (now - calendar.timegm(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
                except Exception:
                    age = -1
                t = (a.get("transactions") or {}).get("h1") or {}
                pc = a.get("price_change_percentage") or {}
                db.execute("INSERT INTO sol_radar VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (pool, now, (a.get("name") or "")[:30], age, num(a.get("fdv_usd")) or num(a.get("market_cap_usd")), liq,
                            num(pc.get("h1")), num(pc.get("h6")), int(num(t.get("buys"))), int(num(t.get("sells"))), int(num(t.get("buyers"))),
                            num((a.get("volume_usd") or {}).get("h1")), num(a.get("base_token_price_usd")), src))
                n += 1
        db.execute("DELETE FROM sol_radar WHERE ts<?", (now - 10 * 86400,))
        db.commit()
        print(f"[sol radar] {n} snapshots saved")
    except Exception as e:
        print("sol radar failed:", type(e).__name__)


def one_cycle():
    cycle_t0 = time.time()
    now = time.time()
    candidates = []
    alerts = 0

    for network in SCAN_NETWORKS:
        pools = {}
        for dur in DURATIONS:
            data = get_json(f"{GT}/networks/{network}/trending_pools",
                            {"duration": dur})
            time.sleep(CALL_GAP)
            if not data:
                continue
            for p in data.get("data", []):
                a = p.get("attributes") or {}
                if a.get("address"):
                    pools[a["address"]] = (p, a)

        # Dec 18: Solana radar switched off at the user's request after a 4-day test (1,498 pools; of 7 growers 3x+ none was tradeable earlier than the scanner:
        # the early ones had under $30k market cap with liquidity above market cap). sol_radar() is kept so it can be re-enabled by restoring the call below.
        # if network == "solana":
        #     sol_radar(db)
        # Dec 24: BSC radar removed (0 later-2x coins in 6,165 pools). Function kept.

        radar_set = set()
        if network == "eth":
            # Dec 13 (CLAWDE): GeckoTerminal's ETH trending list is dominated by big tokens, so a real early coin can stay off it for hours.
            # The radar's newest-pool list is also fed through the normal checks, but only ever as a HIGH RISK WATCH (never a normal alert).
            try:
                found = []
                # Dec 22: ETH new-pool radar removed (radartest: 0 of 10 later 2x coins were seen by it before the scanner did). Function kept.
                db.execute("CREATE TABLE IF NOT EXISTS eth_radar (pool TEXT, ts REAL, symbol TEXT, age_h REAL, fdv REAL, liq REAL, h1 REAL, h6 REAL, buys INTEGER, sells INTEGER, buyers INTEGER, vol1 REAL, price REAL)")
                for p, a in []:
                    ad = a.get("address")
                    t = (a.get("transactions") or {}).get("h1") or {}
                    if ad and ad not in pools and num(a.get("reserve_in_usd")) >= 15000 and num(t.get("buyers")) >= 50 \
                            and num((a.get("price_change_percentage") or {}).get("h1")) >= 10 and pool_age_h(a) >= RADAR_MIN_AGE_H:
                        found.append((num(t.get("buyers")), ad, p, a))
                for _, ad, p, a in sorted(found, key=lambda x: -x[0])[:5]:
                    pools[ad] = (p, a)
                    radar_set.add(ad)
                if radar_set:
                    print(f"[eth radar] {len(radar_set)} momentum pools added to the checks (watch-only)")
            except Exception as e:
                print("eth radar feed failed:", type(e).__name__)
            # Dec 18 (WARTIME 0xf64c: a 3.5-day-old pool woke up and the trending list only showed it hours later): also look at the most active
            # ETH pools of the last 24h, not only the newest ones. One GeckoTerminal call about every 8 minutes; same checks, watch-only, recorded in eth_radar for the Dec 22 test.
            try:
                global _eth_active_last
                if time.time() - _eth_active_last >= 450:
                    _eth_active_last = time.time()
                    data = get_json(f"{GT}/networks/eth/pools", {"sort": "h24_tx_count_desc", "page": 1})
                    added = 0
                    for p in (data or {}).get("data", []):
                        a = p.get("attributes") or {}
                        ad = a.get("address")
                        if not ad:
                            continue
                        t = (a.get("transactions") or {}).get("h1") or {}
                        pc = a.get("price_change_percentage") or {}
                        liq = num(a.get("reserve_in_usd"))
                        if liq >= 3000 and 0 < (num(a.get("fdv_usd")) or num(a.get("market_cap_usd"))) <= 50e6 and not db.execute("SELECT 1 FROM eth_radar WHERE pool=? AND ts>?", (ad, time.time() - 480)).fetchone():
                            try:
                                age = (time.time() - calendar.timegm(time.strptime(a["pool_created_at"][:19], "%Y-%m-%dT%H:%M:%S"))) / 3600
                            except Exception:
                                age = -1
                            db.execute("INSERT INTO eth_radar VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                       (ad, time.time(), (a.get("name") or "")[:30], age, num(a.get("fdv_usd")) or num(a.get("market_cap_usd")), liq,
                                        num(pc.get("h1")), num(pc.get("h6")), int(num(t.get("buys"))), int(num(t.get("sells"))), int(num(t.get("buyers"))),
                                        num((a.get("volume_usd") or {}).get("h1")), num(a.get("base_token_price_usd"))))
                        if ad not in pools and liq >= 15000 and num(t.get("buyers")) >= 40 and num(pc.get("h1")) >= 10 and added < 3 and pool_age_h(a) >= RADAR_MIN_AGE_H and 0 < (num(a.get("fdv_usd")) or num(a.get("market_cap_usd"))) <= 50e6:
                            pools[ad] = (p, a)
                            radar_set.add(ad)
                            added += 1
                    db.commit()
                    if added:
                        print(f"[eth active] {added} active older pools added to the checks (watch-only)")
            except Exception as e:
                print("eth active feed failed:", type(e).__name__)

        lowcap = set()
        if network == 'solana':
            for sort in ('h24_volume_usd_desc', 'h24_tx_count_desc'):
                data = get_json(f"{GT}/networks/solana/dexes/pumpswap/pools", {'sort': sort})
                time.sleep(CALL_GAP)
                if not data:
                    continue
                for p in data.get('data', []):
                    a = p.get('attributes') or {}
                    if a.get('address') and a['address'] not in pools:
                        pools[a['address']] = (p, a)
                        lowcap.add(a['address'])
        # Dec 31: volume-list feed (Solana and BNB). The trending lists can miss coins that fit our rules (covercheck: 4 of 9 fitting pools never scored).
        # Pools from GeckoTerminal's most active lists (24h volume and 24h transactions) that already pass age, liquidity and +10% 1h go through the same
        # normal checks and rules as everything else. Throttled to one refresh per chain every ~8 minutes. Logged in volfeed_log for the review.
        volfeed = set()
        if network in ("solana", "bsc"):
            try:
                global _vol_last
                if time.time() - _vol_last.get(network, 0) >= 900:
                    _vol_last[network] = time.time()
                    db.execute("CREATE TABLE IF NOT EXISTS volfeed_log (chain TEXT, pool TEXT, symbol TEXT, ts REAL, fdv REAL, h1 REAL)")
                    fetched = fit_now = 0
                    # Jan 1: also the busiest pools of each big exchange on its own (a coin can rank low on the whole chain but high on its exchange)
                    dex_lists = {"solana": ["raydium", "raydium-clmm", "meteora", "meteora-damm-v2"], "bsc": ["pancakeswap_v2", "pancakeswap-v3-bsc"]}[network]
                    feeds = [(f"{GT}/networks/{network}/pools", {"sort": sort, "page": page}) for sort, page in (("h24_volume_usd_desc", 1),)]   # Jan 2: page 2 and the transactions list dropped (the per-exchange lists cover them; scans had slowed from ~220s to 320-460s)
                    feeds += [(f"{GT}/networks/{network}/dexes/{dx}/pools", {"sort": "h24_volume_usd_desc"}) for dx in dex_lists]
                    for feed_url, feed_params in feeds:
                        data = get_json(feed_url, feed_params)
                        if not data:   # Jan 1: Solana's per-exchange lists came back empty (rate limit right after the trending calls): wait and try once more
                            time.sleep(CALL_GAP * 3)
                            data = get_json(feed_url, feed_params)
                        time.sleep(CALL_GAP)
                        if not data:
                            continue
                        for p in data.get("data", []):
                            a = p.get("attributes") or {}
                            ad = a.get("address")
                            pc = a.get("price_change_percentage") or {}
                            fetched += 1
                            fit_now += bool(ad and num(a.get("reserve_in_usd")) >= 15000 and num(pc.get("h1")) >= 10 and pool_age_h(a) >= RADAR_MIN_AGE_H)
                            if ad and ad not in pools and ad not in volfeed and num(a.get("reserve_in_usd")) >= 15000 and num(pc.get("h1")) >= 10 \
                                    and pool_age_h(a) >= RADAR_MIN_AGE_H:
                                pools[ad] = (p, a)
                                volfeed.add(ad)
                                if not db.execute("SELECT 1 FROM volfeed_log WHERE chain=? AND pool=?", (network, ad)).fetchone():
                                    db.execute("INSERT INTO volfeed_log VALUES (?,?,?,?,?,?)", (network, ad, (a.get("name") or "")[:30], time.time(),
                                               num(a.get("fdv_usd")) or num(a.get("market_cap_usd")), num(pc.get("h1"))))
                    db.commit()
                    db.execute("CREATE TABLE IF NOT EXISTS volfeed_check (chain TEXT, ts REAL, fetched INTEGER, fit INTEGER, new INTEGER)")
                    db.execute("INSERT INTO volfeed_check VALUES (?,?,?,?,?)", (network, time.time(), fetched, fit_now, len(volfeed)))
                    db.commit()
                    print(f"[volume feed check] {network}: {fetched} pools read, {fit_now} fit age/liquidity/+10%, {len(volfeed)} new to the scanner")
                    if volfeed:
                        print(f"[volume feed] {len(volfeed)} extra pools on {network} added to the normal checks")
            except Exception as e:
                print("volume feed failed:", type(e).__name__)
        rejected = Counter()
        passed = 0
        for pool, (p, a) in pools.items():
            db.commit()  # never hold the database lock during slow web calls
            info, reason = assess(a, network in EVM_WATCH_ONLY, network)
            if reason:
                rejected[reason] += 1
                log_near_miss(db, network, pool, a, reason, now)
                log_candidate(db, network, pool, a, reason, now)
                continue
            try:
                token = p["relationships"]["base_token"]["data"]["id"].split("_", 1)[1]
            except (KeyError, TypeError, IndexError):
                rejected["no token id"] += 1
                continue
            lane = 'LOW-CAP' if pool in lowcap else 'MOMENTUM'
            if lane == 'LOW-CAP' and (info['fdv'] > 100000 or info['age_h'] < 3 or info['buyers'] < 60):
                log_candidate(db, network, pool, a, 'lowcap rules', now)
                rejected['lowcap rules'] += 1
                continue
            info['label'] = lane + ' TOKEN'
            if pool in radar_set:
                info["reasons"].append("Found by the ETH early radar (newest-pool list), not by the trending list")
            watch_reason = "overextended" if info.get("overextended") else None   # set when only the creator-risk, too-young, 24h or overextended rule stands in the way: sent as a HIGH RISK WATCH, not a normal alert
            if pool in radar_set:
                watch_reason = (watch_reason + " + " if watch_reason else "") + "radar find"
            passed += 1
            log_candidate(db, network, pool, a, 'passed', now, info)

            hits = match_token(info["symbol"], info["symbol"])
            trend_sources = {s for s, k in hits if s != "coingecko"}
            if trend_sources:
                info["score"] = min(100, info["score"] + 10 * len(trend_sources))
                info["reasons"].append(
                    "Narrative: trending as "
                    + ", ".join(k for s, k in hits if s != "coingecko"))
            if any(s == "coingecko" for s, k in hits):
                info["risk"] = min(100, info["risk"] + 15)
                info["reasons"].append(
                    "Warning: name matches a trending CoinGecko coin, possible copycat")

            info["score"] = round(info["score"])
            info["risk"] = min(100, round(info["risk"]))

            db.execute("INSERT INTO momentum_log VALUES (?,?,?,?,?,?,?,?,?)",
                       (network, pool, info["symbol"], now, info["score"],
                        info["risk"], info["price"], info["fdv"], info["liq"]))
            candidates.append((info["score"], info["risk"], network, info))

            last = db.execute(
                "SELECT MAX(sent_at) FROM momentum_alerts WHERE chain = ? AND pool = ?",
                (network, pool)).fetchone()[0]
            recently = last is not None and now - last < REALERT_AFTER
            if last is not None and not recently:
                # Dec 13 (FINE): a second normal alert at 2.7x the market cap of the first one was a poor entry (it rugged hours later).
                # A repeat alert at more than 2x the first alert's market cap is sent only as a labelled HIGH RISK WATCH.
                first_fdv = db.execute("SELECT fdv FROM momentum_alerts WHERE chain = ? AND pool = ? ORDER BY sent_at LIMIT 1", (network, pool)).fetchone()
                if first_fdv and first_fdv[0] and info["fdv"] > 2 * first_fdv[0]:
                    up = info["fdv"] / first_fdv[0]
                    watch_reason = (watch_reason + " + " if watch_reason else "") + f"re-alert (market cap already {up:.1f}x since the first alert)"
                    info["reasons"].append(f"Warning: this coin was already alerted at ${first_fdv[0]:,.0f} market cap and is now {up:.1f}x higher")
            # Dec 24 review: every alert above $5M market cap lost (SAKURA, MEH, FINE #2, KURO: paper 0.70x, none peaked above +20%), so those go out as a labelled HIGH RISK WATCH only.
            if network == "base":   # Dec 30: Base test, watch-only for a few weeks
                watch_reason = (watch_reason + " + " if watch_reason else "") + "Base test: watch only"
            if info["fdv"] > ALERT_MAX_MCAP:
                watch_reason = (watch_reason + " + " if watch_reason else "") + "market cap above $5M"
            min_score = 50 if info.get("lane") else MIN_SCORE   # early-runner lanes get a slightly lower score bar
            if info["score"] >= min_score and info["risk"] > WATCH_MAX_RISK and not recently:
                shadow_log(db, network, pool, info, "risk above limit", now)
            if info["score"] >= min_score and info["risk"] <= WATCH_MAX_RISK and not recently:
                if info["risk"] > MAX_RISK:
                    watch_reason = (watch_reason + " + " if watch_reason else "") + "risk above limit"
                    print("(high-risk watch candidate " + info["symbol"] + " on " + network + ": risk " + str(info["risk"]) + " is above the normal limit)")
                dup = larger_same_symbol(network, info['symbol'], token, info['liq'])
                if dup >= 1:
                    info['risk'] = min(100, info['risk'] + 15)
                    info['reasons'].append(f'Warning: {dup} larger token(s) on this chain use the same name')
                    if info['risk'] > MAX_RISK:
                        # Watch-only since Dec 11: a rough name-match heuristic (MOONCAT, AU79, NOVA...) was silently blocking 5 coins a day with scores 86-95.
                        watch_reason = (watch_reason + " + " if watch_reason else "") + "same name as larger token"
                        print('(high-risk watch candidate ' + info['symbol'] + ': same name as ' + str(dup) + ' larger token(s))')
                from washcheck import wash_check
                time.sleep(CALL_GAP)
                bad, wnote = wash_check(network, pool)
                if not bad and wnote == "unavailable":
                    info["reasons"].append("Warning: the bot-buying check could not run (trade data unavailable)")
                if bad:
                    shadow_log(db, network, pool, info, "bot-like buying", now)
                    print("(skipped " + info["symbol"] + ": bot-like buying, " + wnote + ")")
                    continue
                if info["fdv"] > 0 and info["liq"] > info["fdv"]:
                    if info["risk"] + 15 > MAX_RISK:
                        shadow_log(db, network, pool, info, "liquidity above market cap", now)
                        print("(skipped " + info["symbol"] + ": liquidity is above market cap)")
                        continue
                    info["risk"] += 15
                    info["reasons"].append("Warning: liquidity is larger than market cap")
                if network == "solana":
                    from safety import cached_safety, log_safety, safety_check
                    sc = cached_safety(db, network, pool, now)
                    if sc is None:
                        sc = safety_check(token)
                        log_safety(db, network, pool, info["symbol"], sc, now)
                    if sc["block"] or (sc["risk_add"] and info["risk"] + sc["risk_add"] > MAX_RISK):
                        print("(skipped " + info["symbol"] + ": safety check, " + sc["note"] + ")")
                        shadow_log(db, network, pool, info, "safety check (authority/sellability)", now)
                        continue
                    info["risk"] += sc["risk_add"]
                    if sc["note"]:
                        info["reasons"].append(sc["note"])
                if network == "solana":
                    from creator import cached_dev, dev_check, log_dev
                    dv = cached_dev(db, network, pool, now)
                    if dv is None:
                        dv = dev_check(token)
                        log_dev(db, network, pool, info["symbol"], dv, now)
                    if dv["risk_add"] and info["risk"] + dv["risk_add"] > MAX_RISK:
                        watch_reason = "creator risk"
                        print("(high-risk watch candidate " + info["symbol"] + ": creator risk, " + dv["note"] + ")")
                    info["risk"] += dv["risk_add"]
                    if dv["note"]:
                        info["reasons"].append(dv["note"])
                if 5 <= info["h1"] < 10:
                    # Dec 31 trial: 1h change between +5% and +10% is sent as a labelled HIGH RISK WATCH (never an alert), tracked like every watch.
                    watch_reason = (watch_reason + " + " if watch_reason else "") + "weak momentum"
                    print("(high-risk watch candidate " + info["symbol"] + " on " + network + ": weak momentum, 1h change " + f"{info['h1']:+.0f}%" + ")")
                if info["h1"] < 5:
                    shadow_log(db, network, pool, info, "weak momentum", now)
                    try:   # Dec 30: remember the 1h change so the +10% line can be tested later (log only)
                        db.execute("CREATE TABLE IF NOT EXISTS weakmom_log (chain TEXT, pool TEXT, ts REAL, h1 REAL, h6 REAL, h24 REAL)")
                        db.execute("INSERT INTO weakmom_log VALUES (?,?,?,?,?,?)", (network, pool, now, info.get("h1"), info.get("h6"), info.get("h24")))
                        db.commit()
                    except Exception:
                        pass
                    print("(skipped " + info["symbol"] + " on " + network + ": weak momentum, 1h change under +5%)")
                    continue
                if info["h24"] <= -50 and info["h1"] < 50:
                    shadow_log(db, network, pool, info, "falling knife", now)
                    print("(skipped " + info["symbol"] + " on " + network + ": falling knife)")
                    continue
                if info["h24"] < 100:
                    # Watch-only since Dec 9: the wider sample (71 coins) did not support blocking these, so they are sent as a labelled HIGH RISK WATCH and tracked.
                    watch_reason = (watch_reason + " + " if watch_reason else "") + "no big run"
                    print("(high-risk watch candidate " + info["symbol"] + " on " + network + ": no big run, 24h change under +100%)")
                if info["age_h"] < 2:
                    # Trial (Dec 8): of 13 alerts under 2h old, none ended above 1x and 11 died.
                    watch_reason = (watch_reason + " + " if watch_reason else "") + "too young"
                    print("(high-risk watch candidate " + info["symbol"] + " on " + network + ": too young, under 2 hours old)")
                ok, why, summary = security_check(network, token)
                if not ok:
                    shadow_log(db, network, pool, info, "security check", now)
                    print("(skipped " + info["symbol"] + " on " + network + ": " + why + ")")
                    continue
                if network == "solana":
                    # Dec 18: linked-wallet ("bundle") check, display only for now. Results are logged so we can compare them with outcomes before ever using them as a rule.
                    try:
                        import cluster
                        cr = cluster.check(token)
                        info["reasons"].append(cr["summary"])
                        db.execute("CREATE TABLE IF NOT EXISTS cluster_log (chain TEXT, pool TEXT, symbol TEXT, ts REAL, pct REAL, linked INTEGER, looked INTEGER)")
                        if cr.get("ok"):
                            db.execute("INSERT INTO cluster_log VALUES (?,?,?,?,?,?,?)", (network, pool, info["symbol"], now, cr["pct"], cr["linked"], cr["looked"]))
                    except Exception as e:
                        print("cluster check failed:", type(e).__name__)
                if summary:
                    info["reasons"].append(summary)
                    if network != "solana" and ("not available" in summary or "unavailable" in summary):
                        info["risk"] += 20
                        info["reasons"].append("Unverified: no security data, +20 risk")
                        if info["risk"] > MAX_RISK:
                            shadow_log(db, network, pool, info, "unverified token", now)
                            print("(skipped " + info["symbol"] + " on " + network + ": unverified token)")
                            continue
                db.execute("CREATE TABLE IF NOT EXISTS repeat_block (chain TEXT, pool TEXT, ts REAL, PRIMARY KEY (chain, pool))")
                if db.execute("SELECT 1 FROM repeat_block WHERE chain=? AND pool=? AND ts>?", (network, pool, now - 86400)).fetchone():
                    # Skip memory (Dec 8): MIAOMIAO was skipped, then alerted 9 min later when fewer repeat wallets showed up.
                    print("(skipped " + info["symbol"] + " on " + network + ": blocked earlier for repeat wallets, 24h memory)")
                    continue
                try:
                    from ringcheck import repeat_wallets
                    bad = repeat_wallets(db, network, pool)
                except Exception as e:
                    bad = []
                    print("ring check failed:", type(e).__name__)
                if bad:
                    info["risk"] += 10
                    info["reasons"].append("Warning: a wallet that was busy in 2+ of our faded alerts is trading this coin (+10 risk)")
                    if len(bad) >= 5:
                        db.execute("INSERT OR REPLACE INTO repeat_block VALUES (?,?,?)", (network, pool, now))
                        db.commit()
                        shadow_log(db, network, pool, info, "repeat wallets", now)
                        print("(skipped " + info["symbol"] + " on " + network + ": 5 or more repeat wallets)")
                        continue
                    if info["risk"] >= MAX_RISK:
                        watch_reason = (watch_reason + " + " if watch_reason else "") + "repeat wallets"
                        print("(high-risk watch candidate " + info["symbol"] + " on " + network + ": repeat wallets, " + str(len(bad)) + " found)")
                if network != "solana":
                    try:
                        from honeypotapi import honeypot_check
                        blocked, note = honeypot_check(network, token)
                    except Exception as e:
                        blocked, note = False, ""
                        print("honeypot check failed:", type(e).__name__)
                    if blocked:
                        shadow_log(db, network, pool, info, "honeypot or high tax", now)
                        print("(skipped " + info["symbol"] + " on " + network + ": " + note + ")")
                        continue
                    if note:
                        info["reasons"].append(note)
                    locked = _lp_locked.get((network, token.lower()))
                    if info.get("v3"):
                        info["risk"] += 10
                        info["reasons"].append("Warning: V3/V4-style pool, whether its liquidity is locked cannot be verified (+10 risk)")
                        if info["risk"] > MAX_RISK:
                            shadow_log(db, network, pool, info, "liquidity lock unverified", now)
                            print("(skipped " + info["symbol"] + " on " + network + ": V3 pool, lock unverified, over risk limit)")
                            continue
                    elif locked is not None:
                        if locked < 0.5:
                            shadow_log(db, network, pool, info, "liquidity not locked", now)
                            print("(skipped " + info["symbol"] + " on " + network + f": only {locked * 100:.0f}% of liquidity locked or burned)")
                            continue
                        info["reasons"].append(f"Liquidity: {locked * 100:.0f}% of liquidity tokens locked or burned")
                if network == "solana":
                    try:
                        from lpguard import wallet_made_pool
                        unlocked, lpnote = wallet_made_pool(pool)
                    except Exception as e:
                        unlocked, lpnote = False, ""
                        print("lp guard failed:", type(e).__name__)
                    if unlocked:
                        shadow_log(db, network, pool, info, "liquidity not locked", now)
                        print("(skipped " + info["symbol"] + " on " + network + ": " + lpnote + ")")
                        continue
                    if lpnote:
                        info["reasons"].append(lpnote)
                if network == "solana":
                    try:
                        from rugcheckapi import creator_rug_history
                        rugged_before, note = creator_rug_history(token)
                    except Exception as e:
                        rugged_before, note = False, ""
                        print("rugcheck failed:", type(e).__name__)
                    if not rugged_before:
                        # Dec 12 (CLAVICULAR): blocked 08:28-09:13 as "creator rugged before", then alerted 17:48 when RugCheck did not answer, and rugged. Remember the block for 24h.
                        try:
                            if db.execute("SELECT 1 FROM shadow WHERE chain=? AND pool=? AND reason='creator rugged before' AND first_seen>?", (network, pool, now - 86400)).fetchone():
                                rugged_before, note = True, "creator flagged earlier today (remembered 24h)"
                        except Exception as e:
                            print("rug memory failed:", type(e).__name__)
                    if rugged_before:
                        shadow_log(db, network, pool, info, "creator rugged before", now)
                        print("(skipped " + info["symbol"] + " on " + network + ": " + note + ")")
                        continue
                    if note:
                        info["reasons"].append(note if note.startswith("RugCheck score") else "RugCheck: " + note)
                    if "unavailable" in (note or ""):
                        info["reasons"].append("RugCheck did not answer, creator history not checked")
                if watch_reason:
                    db.execute("CREATE TABLE IF NOT EXISTS watch_alerts (chain TEXT, pool TEXT, symbol TEXT, reason TEXT, sent_at REAL, price_usd REAL, fdv REAL, PRIMARY KEY (chain, pool))")
                    seen_before = db.execute("SELECT 1 FROM watch_alerts WHERE chain=? AND pool=?", (network, pool)).fetchone()
                    last_hour = db.execute("SELECT COUNT(*) FROM watch_alerts WHERE sent_at>?", (now - 3600,)).fetchone()[0]
                    if seen_before or last_hour >= WATCH_PER_HOUR or info["risk"] > WATCH_MAX_RISK:
                        shadow_log(db, network, pool, info, watch_reason, now)
                        print("(watch not sent for " + info["symbol"] + ": already sent, hourly limit, or risk too high)")
                        continue
                    lane = info.get("lane")
                    if lane:
                        watch_reason = lane + ": " + watch_reason
                        info["label"] = lane + " WATCH (" + watch_reason.split(": ", 1)[1] + ")"
                        info["reasons"].insert(0, "Matches the early-runner profile from our 7-day study (small sample, many such coins still fail). Only a watch: blocked by '" + watch_reason.split(": ", 1)[1] + "'. Take profit early, do not hold." if lane.startswith("YOUNG") else "Matches the early-runner profile from our 7-day study (small sample, many such coins still fail). Only a watch: blocked by '" + watch_reason.split(": ", 1)[1] + "'. Fast flip only.")
                    else:
                        info["label"] = "HIGH RISK WATCH (" + watch_reason + ")"
                        info["reasons"].insert(0, "Only a watch, not a normal alert: blocked by the '" + watch_reason + "' rule. Fast flip only. Paper result so far is a small loss.")
                    t_send = time.time()
                    sent = send_telegram(build_alert(network, pool, token, info))
                    log_lag(db, "watch", network, pool, info["symbol"], now, t_send, time.time(), sent is not False)
                    if sent is not False:
                        db.execute("INSERT OR IGNORE INTO watch_alerts VALUES (?,?,?,?,?,?,?)",
                                   (network, pool, info["symbol"], watch_reason, now, info["price"], info["fdv"]))
                        shadow_log(db, network, pool, info, "watch " + watch_reason, now)
                        print("*** HIGH RISK WATCH: " + info["symbol"] + " on " + network + " (" + watch_reason + ")")
                        db.commit()
                    continue
                if info.get("lane"):
                    info["reasons"].insert(0, "Also matches the early-runner profile (" + info["lane"] + ") from our 7-day study. Small sample, many such coins still fail.")
                text = build_alert(network, pool, token, info)
                t_send = time.time()
                sent = send_telegram(text)
                log_lag(db, "alert", network, pool, info["symbol"], now, t_send, time.time(), sent is not False)
                if sent is None:
                    print("\n" + text + "\n")
                if sent is not False:
                    db.execute(
                        "INSERT INTO momentum_alerts VALUES (?,?,?,?,?,?,?,?,?)",
                        (network, pool, info["symbol"], token, now, info["score"],
                         info["risk"], info["price"], info["fdv"]))
                    db.commit()   # record the alert right away: if the run is stopped after sending, it must not be sent again
                    alerts += 1
                    print(f"*** ALERT: {info['symbol']} on {network} "
                          f"score {info['score']} risk {info['risk']}")

        db.commit()
        print(f"[{network}] {len(pools)} trending pools | {passed} passed filters | "
              f"rejected: {dict(rejected)}")

    candidates.sort(key=lambda c: c[0], reverse=True)
    print(f"\n--- Momentum cycle done | {len(candidates)} candidates | {alerts} alerts | {time.time() - cycle_t0:.0f}s ---")
    for score, risk, network, i in candidates[:5]:
        print(f"   {i['symbol']} [{network}] | score {score} risk {risk} | "
              f"mcap ${i['fdv']:,.0f} | liq ${i['liq']:,.0f} | "
              f"1h {i['h1']:+.0f}% 6h {i['h6']:+.0f}% 24h {i['h24']:+.0f}% | "
              f"buyers {i['buyers']}")
    if not candidates:
        print("   (no token passed all filters this cycle)")


print("Momentum scanner started (Solana, Base, BNB Chain, Ethereum). "
      "Press CTRL + C to stop.")
try:
    while True:
        try:
            one_cycle()
        except sqlite3.OperationalError as e:
            print("database busy, retrying:", e)
            try:
                db.rollback()
            except Exception:
                pass
            time.sleep(10)
            continue
        print()
        time.sleep(CYCLE_EVERY)
except KeyboardInterrupt:
    print("\nStopped.")






