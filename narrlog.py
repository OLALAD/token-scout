"""narrlog.py: LOG-ONLY. For every alert and watch ever sent (newest first, a few per run), record GeckoTerminal token info:
X handle, website, Telegram, description, GT score, plus a rough theme guessed from name and description. Never alerts, never blocks.
Later: narrreport.py checks whether any of it goes with winners."""
import re, sqlite3, sys, time
import requests
import gtlimit
import walletwatch

MAX_PER_RUN = 10
H = {"accept": "application/json", "user-agent": "Mozilla/5.0"}
THEMES = [
    ("ai", r"\b(ai|gpt|agent|claude|grok|llm|neural|robot|bot|openai|sentient|terminal)\b"),
    ("politics", r"(trump|biden|maga|election|vote|president|kamala|putin|vance|doge ?gov|congress)"),
    ("celebrity", r"(elon|musk|kanye|drake|taylor|messi|ronaldo|snoop|mrbeast|vitalik|cz\b)"),
    ("seasonal", r"(xmas|christmas|santa|grinch|new ?year|2027|2026|halloween|easter|snow)"),
    ("religion", r"(jesus|god\b|allah|bible|angel|satan|church)"),
    ("animal", r"(dog|cat|pepe|frog|doge|shib|inu\b|bear|bull|monkey|ape\b|penguin|fish|bird|hamster|wolf|goat|duck|pig|rabbit|bunny|cow)"),
    ("meme culture", r"(wojak|chad|based|rizz|sigma|brainrot|skibidi|npc|gigachad|degen|meme)"),
    ("crypto", r"(btc|bitcoin|solana|ethereum|defi|bnb|usdt|binance|coin\b|token\b|pump)"),
]

def theme(text):
    t = (text or "").lower()
    for name, rx in THEMES:
        if re.search(rx, t): return name
    return "other"

def main(limit=MAX_PER_RUN, test=False):
    db = sqlite3.connect("tokens.db", timeout=30)
    db.execute("create table if not exists narr_log (chain text, pool text, token text, symbol text, kind text, ts real, twitter text, telegram text, website text, desc_len integer, gt_score real, theme text, got_info integer, primary key (chain, pool))")
    todo = []
    for kind, tb in (("alert", "momentum_alerts"), ("watch", "watch_alerts")):
        extra = ",token" if kind == "alert" else ",NULL"
        for ch, pool, sym, sent, tok in db.execute(f"select chain,pool,symbol,sent_at{extra} from {tb} where sent_at>? and chain in ('solana','eth','bsc','base') order by sent_at desc", (time.time() - 30 * 86400,)):
            if db.execute("select 1 from narr_log where chain=? and pool=?", (ch, pool)).fetchone(): continue
            todo.append((sent, kind, ch, pool, sym, tok))
    todo.sort(reverse=True); done = 0
    for sent, kind, ch, pool, sym, tok in todo[:limit]:
        try:
            tok = walletwatch.token_of(ch, pool, tok)
            if not tok: db.execute("insert or ignore into narr_log values (?,?,?,?,?,?,?,?,?,?,?,?,?)", (ch, pool, None, sym, kind, time.time(), None, None, None, 0, None, theme(sym), 0)); db.commit(); continue
            gtlimit.wait()
            r = requests.get(f"https://api.geckoterminal.com/api/v2/networks/{ch}/tokens/{tok}/info", headers=H, timeout=20)
            if r.status_code == 429: print("narrlog: rate limited, stopping this run"); break
            a = ((r.json().get("data") or {}).get("attributes") or {}) if r.status_code == 200 else {}
            web = next((w for w in (a.get("websites") or []) if w), None); desc = a.get("description") or ""
            row = (ch, pool, tok, sym, kind, time.time(), a.get("twitter_handle"), a.get("telegram_handle"), web, len(desc), a.get("gt_score"), theme(f"{a.get('name') or ''} {sym} {desc}"), 1 if a else 0)
            db.execute("insert or ignore into narr_log values (?,?,?,?,?,?,?,?,?,?,?,?,?)", row); db.commit(); done += 1
            if test: print(row[3:], "|", row[6:])
        except Exception as e: print("narrlog failed:", type(e).__name__)
    left = len(todo) - done
    print(f"narrlog: logged {done} this run, about {max(left,0)} still waiting")

if __name__ == "__main__":
    main(limit=6 if "--test" in sys.argv else MAX_PER_RUN, test="--test" in sys.argv)
