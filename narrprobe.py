"""narrprobe.py (read-only): what free narrative/community data can we get for coins? GeckoTerminal token info, pump.fun metadata, public Telegram page, Reddit."""
import sqlite3, re, time, requests
import gtlimit
db = sqlite3.connect("tokens.db")
toks = db.execute("select symbol,token,chain from momentum_alerts where token is not null and chain='solana' order by sent_at desc limit 14").fetchall()
H = {"accept": "application/json", "user-agent": "Mozilla/5.0"}
stats = dict(n=0, gt=0, desc=0, tw=0, tg=0, web=0, pump=0, tgcount=0)
for sym, tok, ch in toks:
    stats["n"] += 1; line = f"{sym:10}"
    try:
        gtlimit.wait()
        r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{tok}/info", headers=H, timeout=20)
        a = (r.json().get("data") or {}).get("attributes") or {} if r.status_code == 200 else {}
    except Exception: a = {}
    if a: stats["gt"] += 1
    tw, tg, web, desc = a.get("twitter_handle"), a.get("telegram_handle"), [w for w in (a.get("websites") or []) if w], (a.get("description") or "")
    stats["tw"] += bool(tw); stats["tg"] += bool(tg); stats["web"] += bool(web); stats["desc"] += bool(desc)
    line += f" GT:{'yes' if a else 'no'} tw:{tw or '-'} tg:{tg or '-'} web:{'y' if web else '-'} desc:{len(desc)}ch gtscore:{a.get('gt_score')}"
    try:
        p = requests.get(f"https://frontend-api-v3.pump.fun/coins/{tok}", headers=H, timeout=15)
        line += f" | pump.fun api {p.status_code}"
        if p.status_code == 200:
            stats["pump"] += 1; j = p.json(); line += f" replies:{j.get('reply_count')} tw:{bool(j.get('twitter'))} tg:{bool(j.get('telegram'))}"
    except Exception as e: line += f" | pump.fun err {type(e).__name__}"
    if tg:
        try:
            t = requests.get(f"https://t.me/{tg}", headers=H, timeout=15).text
            m = re.search(r"([\d\s,]+)\s*(members|subscribers)", t)
            if m: stats["tgcount"] += 1; line += f" | TG {m.group(0).strip()}"
            else: line += " | TG page no count"
        except Exception: line += " | TG err"
    print(line)
print("\nsummary:", stats)
try:
    r = requests.get("https://www.reddit.com/search.json", params={"q": "solana memecoin", "limit": 3, "sort": "new"}, headers=H, timeout=15)
    print("reddit search.json status:", r.status_code)
except Exception as e: print("reddit err", type(e).__name__)
