"""
Builds a static website (folder 'site') from tokens.db, reusing the page code in webapp.py.
The cloud workflow runs this every cycle and publishes the folder with GitHub Pages.
"""
import html
import os
import re
import shutil
import sys
import time

src = open("webapp.py", encoding="utf-8").read()
ns = {"__name__": "webapp_lib"}
exec(compile(src.split("class Handler")[0], "webapp.py", "exec"), ns)
ns["REFRESH"] = 120

OUT = "site"
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT + "/coin")


def finish(text):
    text = text.replace('<meta name="theme-color"', '<meta name="robots" content="noindex">'
                        '<meta name="theme-color"', 1)
    text = text.replace("so a gap means the phone was asleep", "so a gap means a cloud run was missed")
    text = text.replace("Recorded data has gaps whenever the phone sleeps.",
                        "Recorded data can have gaps if a cloud run was missed.")
    return text


def shadow_section():
    db = ns["connect"]()
    q, esc, money, pct_html = ns["q"], ns["esc"], ns["money"], ns["pct_html"]
    rows = q(db, "SELECT chain, pool, symbol, reason, first_seen, price_usd, fdv FROM shadow "
                 "ORDER BY first_seen DESC LIMIT 40")
    if not rows:
        return ""
    trs = []
    for chain, pool, sym, reason, t0, p0, fdv in rows:
        px = [p for (p,) in q(db, "SELECT price_usd FROM shadow_prices WHERE chain=? AND pool=? "
                                   "AND ts>? ORDER BY ts", (chain, pool, t0)) if p]
        best = (max(px) / p0 - 1) * 100 if px and p0 else None
        now = (px[-1] / p0 - 1) * 100 if px and p0 else None
        trs.append(f"<tr><td>{esc(sym)}</td><td>{esc(reason)}</td><td>{esc(ns['when'](t0))}</td>"
                   f"<td class=\"num\">{money(fdv)}</td><td class=\"num\">{pct_html(best)}</td>"
                   f"<td class=\"num\">{pct_html(now)}</td></tr>")
    return ("<h2>Skipped by the rules (what happened after)</h2><div class=\"box scroll\"><table>"
            "<tr><th>Token</th><th>Skipped because</th><th>When</th><th class=\"num\">Mcap</th>"
            "<th class=\"num\">Best since</th><th class=\"num\">Now</th></tr>"
            + "".join(trs) + "</table></div>")


home_html = ns["home"]()
try:
    extra = shadow_section()
except Exception as e:
    print("shadow section skipped:", type(e).__name__)
    extra = ""
if extra:
    home_html = home_html.replace('<div class="note">', extra + '<div class="note">', 1)
home_html = re.sub(r'href="/coin/([^"/]+)/([^"/]+)"', r'href="coin/\1-\2.html"', home_html)
open(f"{OUT}/index.html", "w", encoding="utf-8").write(finish(home_html))

db = ns["connect"]()
pools = ns["q"](db, "SELECT DISTINCT chain, pool FROM momentum_alerts")
n = 0
for chain, pool in pools:
    try:
        page = ns["coin"](chain, pool)
    except Exception as e:
        print("coin page failed:", chain, pool[:8], type(e).__name__)
        continue
    if page:
        page = page.replace('href="/"', 'href="../index.html"')
        open(f"{OUT}/coin/{chain}-{pool}.html", "w", encoding="utf-8").write(finish(page))
        n += 1
open(f"{OUT}/.nojekyll", "w").close()
print(f"site built: index + {n} coin pages")
