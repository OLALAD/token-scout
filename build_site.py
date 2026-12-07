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
ns["REFRESH"] = 300

OUT = "site"
shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT + "/coin")


LIVE_JS = r'''
<script>
(function(){
  var CH={solana:"solana",eth:"ethereum",base:"base",bsc:"bsc"};
  var items=[].slice.call(document.querySelectorAll("[data-pool]"));
  if(!items.length) return;
  var bar=document.createElement("div");
  bar.style.cssText="position:fixed;left:0;right:0;bottom:0;padding:6px 12px;font-size:12px;text-align:center;background:var(--card);border-top:1px solid var(--line);color:var(--muted)";
  bar.textContent="Live prices: connecting...";
  document.body.appendChild(bar);
  function money(x){return x?"$"+Math.round(x).toLocaleString("en-US"):"-";}
  function pct(c){var cls=c>0?"up":c<0?"down":"muted";return '<span class="'+cls+'">'+(c>0?"+":"")+Math.round(c)+"%</span>";}
  function fetchChunk(chain,pools){
    var ctl=("AbortController" in window)?new AbortController():null;
    var timer=setTimeout(function(){if(ctl)ctl.abort();},8000);
    return fetch("https://api.dexscreener.com/latest/dex/pairs/"+CH[chain]+"/"+pools.join(","),{cache:"no-store",signal:ctl?ctl.signal:undefined})
      .then(function(r){clearTimeout(timer);if(!r.ok)throw new Error(r.status);return r.json();})
      .then(function(j){return j.pairs||[];})
      .catch(function(e){clearTimeout(timer);throw e;});
  }
  function apply(chain,pairs){
    var n=0;
    pairs.forEach(function(p){
      var addr=String(p.pairAddress||"");
      items.forEach(function(el){
        if(el.dataset.chain!==chain) return;
        var a=el.dataset.pool;
        if(a!==addr && a.toLowerCase()!==addr.toLowerCase()) return;
        var scope=el.classList.contains("card")?el:document;
        var price=parseFloat(p.priceUsd), entry=parseFloat(el.dataset.entry), mc=p.fdv||p.marketCap;
        var pe=scope.querySelector(".live-pct"), me=scope.querySelector(".live-mcap");
        if(pe&&price&&entry) pe.innerHTML=pct((price/entry-1)*100);
        if(me&&mc) me.textContent=money(mc);
        n++;
      });
    });
    return n;
  }
  var busy=false;
  function tick(){
    if(busy||document.hidden) return;
    busy=true;
    var by={};
    items.forEach(function(el){(by[el.dataset.chain]=by[el.dataset.chain]||[]).push(el.dataset.pool);});
    var jobs=[];
    Object.keys(by).forEach(function(c){
      if(!CH[c]) return;
      var list=by[c];
      for(var i=0;i<list.length;i+=30){
        (function(chunk){jobs.push(fetchChunk(c,chunk).then(function(pairs){return apply(c,pairs);}).catch(function(){return -1;}));})(list.slice(i,i+30));
      }
    });
    Promise.all(jobs).then(function(counts){
      var okc=counts.filter(function(x){return x>=0;});
      var total=okc.reduce(function(a,b){return a+b;},0);
      bar.textContent=okc.length===0?"Live prices unavailable right now, showing the last cloud snapshot (retrying)":(total?("Live prices updating every 15 s. Last update "+new Date().toLocaleTimeString()):"Live prices: no data returned, showing the last cloud snapshot");
    }).catch(function(){
      bar.textContent="Live prices unavailable on this network, showing the last cloud snapshot";
    }).then(function(){busy=false;});
  }
  tick(); setInterval(tick,15000);
  document.addEventListener("visibilitychange",tick);
})();
</script>
'''


HIDE_JS = r'''
<script>
(function(){
  var cards=[].slice.call(document.querySelectorAll(".card[data-pool]"));
  if(!cards.length || document.getElementById("coinmeta")) return;
  var KEY="scout-hidden", hidden=[];
  try{hidden=JSON.parse(localStorage.getItem(KEY)||"[]");}catch(e){}
  var showAll=false;
  var bar=document.createElement("div");
  bar.style.cssText="margin:8px 0;font-size:13px";
  var first=document.querySelector("h2");
  if(first) first.parentNode.insertBefore(bar, first.nextSibling);
  function save(){try{localStorage.setItem(KEY,JSON.stringify(hidden));}catch(e){}}
  function render(){
    var n=0;
    cards.forEach(function(c){
      var id=c.dataset.chain+"/"+c.dataset.pool, isH=hidden.indexOf(id)>=0;
      if(isH) n++;
      c.style.display=(isH&&!showAll)?"none":"";
      c.style.opacity=(isH&&showAll)?"0.45":"";
      var b=c.querySelector(".hidebtn");
      if(b) b.textContent=isH?"restore":"hide";
    });
    bar.innerHTML=n?('<a href="#" id="toggleHidden">'+(showAll?"Stop showing":"Show")+' hidden coins ('+n+')</a>'):"";
    var t=document.getElementById("toggleHidden");
    if(t) t.onclick=function(e){e.preventDefault();showAll=!showAll;render();};
  }
  cards.forEach(function(c){
    var b=document.createElement("button");
    b.className="hidebtn"; b.textContent="hide";
    b.style.cssText="margin-top:8px;font-size:12px;padding:3px 10px;border:1px solid var(--line);background:var(--card);color:var(--muted);border-radius:99px";
    b.onclick=function(e){
      e.preventDefault(); e.stopPropagation();
      var id=c.dataset.chain+"/"+c.dataset.pool, i=hidden.indexOf(id);
      if(i>=0) hidden.splice(i,1); else hidden.push(id);
      save(); render();
    };
    c.appendChild(b);
  });
  render();
})();
</script>
'''


RELOAD_JS = """<script>
setInterval(function(){
  if(document.hidden) return;
  location.replace(location.pathname + "?t=" + Date.now());
}, 120000);
</script>
"""


def finish(text):
    if 'http-equiv="refresh"' in text:
        text = re.sub(r'<meta http-equiv="refresh" content="\d+">', "", text, count=1)
        text = text.replace("</body>", RELOAD_JS + "</body>", 1)
    text = text.replace("</body>", LIVE_JS + HIDE_JS + "</body>", 1)
    text = text.replace('<meta name="theme-color"', '<meta name="robots" content="noindex">'
                        '<meta name="theme-color"', 1)
    text = text.replace("so a gap means the phone was asleep", "so a gap means a cloud run was missed")
    text = text.replace("Recorded data has gaps whenever the phone sleeps.",
                        "Recorded data can have gaps if a cloud run was missed.")
    return text


def shadow_rows(db):
    return ns["q"](db, "SELECT chain, pool, symbol, reason, first_seen, price_usd, fdv, liq, score, risk "
                       "FROM shadow WHERE reason = 'creator risk' AND first_seen >= %s ORDER BY first_seen DESC LIMIT 60" % float(ns["PAGE_START"]))


WHY = {
    "copied name": "Several larger tokens share this name, so it may be a copy of a better-known coin.",
    "bot-like buying": "A handful of wallets made most of the recent buys, a sign of fake volume.",
    "liquidity above market cap": "Its liquidity was larger than its market cap, an oddity seen on rugs.",
    "creator risk": "The wallet that created the token looked risky (new wallet, already sold, or many launches).",
    "safety check (authority/sellability)": "The token failed the authority or the buy-then-sell test.",
    "security check": "It failed the holder check (too concentrated, or too few holders).",
    "falling knife": "It was already down 50% or more in 24 hours with no strong bounce in the last hour.",
    "unverified token": "No security data was available for it, which adds risk, and that pushed it over the limit of 60.",
    "repeat wallets": "Wallets that were busy in several of our earlier faded alerts were trading this coin.",
    "creator rugged before": "RugCheck reports that the wallet that made this token has rugged other tokens before.",
    "honeypot or high tax": "honeypot.is says it cannot be sold, or its buy or sell tax is above 30%.",
    "liquidity not locked": "The pool was created by an ordinary wallet, which holds the liquidity tokens and can pull the liquidity at any time.",
    "liquidity lock unverified": "A V3/V4-style pool: its liquidity lock cannot be verified, and that extra risk pushed it over the limit.",
    "weak momentum": "Its price was up less than 10% in the last hour (or falling), so it did not show clear momentum. Several rugs and fades started from this.",
    "borderline risk": "Its risk was between 46 and 50 and either the 1-hour price was not rising or liquidity was under $15k.",
    "risk above limit": "Its risk score was above the limit of 60, so no alert was sent.",
}


def skipped_page(row):
    chain, pool, sym, reason, t0, p0, fdv, liq, score, risk = row
    db = ns["connect"]()
    q, esc, money, pct_html = ns["q"], ns["esc"], ns["money"], ns["pct_html"]
    when, ago, price_fmt, pct = ns["when"], ns["ago"], ns["price_fmt"], ns["pct"]
    rows = q(db, "SELECT ts, price_usd, fdv, liquidity FROM shadow_prices WHERE chain=? AND pool=? "
                 "AND ts>? ORDER BY ts", (chain, pool, t0))
    prices = [(t, p) for t, p, _, _ in rows if p]
    latest = pct(prices[-1][1], p0) if prices else None
    best = pct(max(p for _, p in prices), p0) if prices else None
    worst = pct(min(p for _, p in prices), p0) if prices else None
    mcap_now = next((f for _, p, f, _l in reversed(rows) if p and f), None)
    liq_now = rows[-1][3] if rows else 0
    chart = ns["line_chart"](t0, [(t0, 0.0)] + [(t, pct(p, p0)) for t, p in prices if p0])
    notes = []
    for table in ("creator_checks", "safety_checks"):
        for (n,) in q(db, f"SELECT note FROM {table} WHERE chain=? AND pool=?", (chain, pool)):
            if n:
                notes.append(f"<div>{esc(n)}</div>")
    notes_html = "".join(notes) or '<div class="muted">No creator or safety notes recorded for this token.</div>'
    slug = ns["DEX_SLUG"][chain]
    embed = f"https://dexscreener.com/{slug}/{pool}?embed=1&theme=dark&trades=1&info=0"
    app = ns["APP_NAME"]
    body = f"""<a href="../index.html">&larr; {esc(app)}</a>
<div id="coinmeta" data-chain="{esc(chain)}" data-pool="{esc(pool)}" data-entry="{p0 or 0}"></div>
<h1 style="margin-top:8px">{esc(sym)} <span class="chip warn">SKIPPED</span> <span class="muted" style="font-size:14px">{esc(ns['CHAIN_LABEL'].get(chain, chain))}</span></h1>
<div class="sub">Skipped {esc(when(t0))} ({esc(ago(t0))}) &middot;
<a href="https://dexscreener.com/{esc(slug)}/{esc(pool)}" target="_blank" rel="noopener">DexScreener</a> &middot;
<a href="https://www.geckoterminal.com/{esc(chain)}/pools/{esc(pool)}" target="_blank" rel="noopener">GeckoTerminal</a></div>
<h2>Why it was skipped</h2>
<div class="box"><div><b>{esc(reason)}</b></div><div class="muted">{esc(WHY.get(reason, "A rule blocked the alert."))}</div></div>
<div class="tiles">
<div class="tile"><div class="v">{esc(price_fmt(p0))}</div><div class="l">price when skipped</div></div>
<div class="tile"><div class="v live-pct">{pct_html(latest)}</div><div class="l">change since skipped</div></div>
<div class="tile"><div class="v">{ns["xmult"](best)}</div><div class="l">peak since skipped ({pct_html(best)})</div></div>
<div class="tile"><div class="v">{pct_html(worst)}</div><div class="l">worst recorded</div></div>
<div class="tile"><div class="v">{money(fdv)}</div><div class="l">market cap when skipped</div></div>
<div class="tile"><div class="v live-mcap">{money(mcap_now)}</div><div class="l">market cap now</div></div>
<div class="tile"><div class="v">{money(liq_now or liq)}</div><div class="l">liquidity</div></div>
<div class="tile"><div class="v">{(score or 0):.0f} / {(risk or 0):.0f}</div><div class="l">score / risk when skipped</div></div>
</div>
<h2>Price since it was skipped (our recorded checks)</h2><div class="box">{chart}</div>
<h2>Live chart and transactions</h2>
<button class="btn" data-src="{esc(embed)}" onclick="var f=document.createElement('iframe');f.src=this.dataset.src;f.title='Live chart and transactions';this.replaceWith(f)">Load live chart and transactions</button>
<div class="sub">Live view from DexScreener. It needs internet and may not load on some networks.</div>
<h2>What the creator and safety checks said</h2><div class="box">{notes_html}</div>
<div class="note">This token was NOT alerted. One coin proves little: judge a rule by its whole group in the
table on the home page. Research tool only, not financial advice.</div>"""
    return ns["page"](f"{sym} (skipped) - {app}", body)


def shadow_section():
    db = ns["connect"]()
    q, esc, money, pct_html = ns["q"], ns["esc"], ns["money"], ns["pct_html"]
    rows = [r[:7] for r in shadow_rows(db)]
    if not rows:
        return ""
    live, junk, seen = [], [], set()
    for chain, pool, sym, reason, t0, p0, fdv in rows:
        recs = q(db, "SELECT price_usd, liquidity FROM shadow_prices WHERE chain=? AND pool=? "
                     "AND ts>? ORDER BY ts", (chain, pool, t0))
        px = [p for p, _ in recs if p]
        best = (max(px) / p0 - 1) * 100 if px and p0 else None
        now = (px[-1] / p0 - 1) * 100 if px and p0 else None
        liq_now = recs[-1][1] if recs else None
        dead = bool(recs) and ((liq_now is not None and liq_now < 1000) or (now is not None and now <= -90))
        key = (chain, sym.lower())
        tr = (f"<tr><td><a href=\"coin/s-{esc(chain)}-{esc(pool)}.html\">{esc(sym)} &rarr;</a></td><td>{esc(reason)}</td>"
              f"<td>{esc(ns['when'](t0))}</td><td class=\"num\">{money(fdv)}</td>"
              f"<td class=\"num\">{ns['xmult'](best)}</td><td class=\"num\">{pct_html(now)}</td></tr>")
        if dead or key in seen:
            junk.append(tr)
        else:
            live.append(tr)
        seen.add(key)
    head = ("<table><tr><th>Token</th><th>Skipped because</th><th>When</th><th class=\"num\">Mcap</th>"
            "<th class=\"num\">Peak since</th><th class=\"num\">Now</th></tr>")
    out = ("<h2>Skipped by the rules (still alive)</h2><div class=\"box scroll\">" + head
           + ("".join(live[:25]) or "<tr><td colspan=6 class=\"muted\">Nothing alive right now.</td></tr>")
           + "</table></div>")
    if junk:
        out += ("<details><summary class=\"muted\">Dead or repeated skips (" + str(len(junk))
                + ") - mostly rugs and the same coin skipped again</summary><div class=\"box scroll\">"
                + head + "".join(junk[:40]) + "</table></div></details>")
    return out


def summary_section():
    import statistics
    db = ns["connect"]()
    q, esc, pct_html = ns["q"], ns["esc"], ns["pct_html"]
    alerts = q(db, "SELECT chain, pool, sent_at, price_usd, fdv FROM momentum_alerts WHERE sent_at >= ?", (ns["PAGE_START"],))
    res = []
    for chain, pool, t0, entry, fdv in alerts:
        px = [p for (p,) in q(db, "SELECT price_usd FROM alert_prices WHERE chain=? AND pool=? "
                                   "AND ts>=? ORDER BY ts", (chain, pool, t0)) if p]
        pk = ns["chart_peak"](db, chain, pool)
        if entry and px:
            res.append(((px[-1] / entry - 1) * 100, (max(px + pk) / entry - 1) * 100,
                        (min(px) / entry - 1) * 100, fdv or 0))
    if not res:
        return ""
    groups = [("All alerts", res),
              ("Low-cap (up to $100k at alert)", [r for r in res if r[3] <= ns["LOW_CAP"]]),
              ("Higher-cap (above $100k)", [r for r in res if r[3] > ns["LOW_CAP"]])]
    rows = []
    for name, g in groups:
        if not g:
            continue
        now = [r[0] for r in g]
        up = sum(1 for x in now if x > 0)
        rows.append(
            f"<tr><td>{esc(name)}</td><td class=\"num\">{len(g)}</td>"
            f"<td class=\"num\">{up} of {len(g)}</td>"
            f"<td class=\"num\">{pct_html(statistics.median(now))}</td>"
            f"<td class=\"num\">{pct_html(statistics.median([r[1] for r in g]))}</td>"
            f"<td class=\"num\">{sum(1 for r in g if r[1] >= 50)}</td>"
            f"<td class=\"num\">{sum(1 for r in g if r[2] <= -50)}</td></tr>")
    note = ("Based on the coins' recorded prices since each alert. "
            "A small sample: treat it as a trend, not proof.")
    return ("<h2>Results so far</h2><div class=\"box scroll\"><table><tr><th>Group</th>"
            "<th class=\"num\">Alerts</th><th class=\"num\">Up now</th>"
            "<th class=\"num\">Median now</th><th class=\"num\">Median best</th>"
            "<th class=\"num\">Hit +50%</th><th class=\"num\">Fell -50%</th></tr>"
            + "".join(rows) + f"</table></div><div class=\"sub\">{note}</div>")


def candidates_section():
    import candidates
    db = ns["connect"]()
    rows = candidates.report_data(db)
    if not rows:
        return ""
    esc, pct_html = ns["esc"], ns["pct_html"]
    trs = []
    for r in rows:
        cells = "".join(f'<td class="num">{pct_html(r[k]) if r[k] is not None else "-"}</td>'
                        for k in ("m1", "m6", "m24"))
        trs.append(f"<tr><td>{esc(r['reason'])}</td><td class=\"num\">{r['seen']}</td>"
                   f"<td class=\"num\">{r['tracked']}</td>{cells}"
                   f"<td class=\"num\">{r['ran2x']}</td><td class=\"num\">{r['dead']}</td></tr>")
    return ("<h2>Everything the scanner looked at, and what happened after</h2>"
            "<div class=\"box scroll\"><table><tr><th>Rejected for</th><th class=\"num\">Seen</th>"
            "<th class=\"num\">Priced</th><th class=\"num\">1h</th><th class=\"num\">6h</th>"
            "<th class=\"num\">24h</th><th class=\"num\">2x+</th><th class=\"num\">-70%</th></tr>"
            + "".join(trs) + "</table></div><div class=\"sub\">Median price change after we first "
            "saw each token (needs 3 or more per group). 2x+ = doubled at some point. -70% = fell 70% "
            "or more at some point. This is how we check whether the filters are too strict or too loose.</div>")


def trials_section():
    import statistics
    db = ns["connect"]()
    q, esc, pct_html = ns["q"], ns["esc"], ns["pct_html"]
    out = []
    for chain, pool, sent, entry, flags in q(db, "SELECT a.chain, a.pool, a.sent_at, a.price_usd, COALESCE(f.flags,'') "
                                                  "FROM momentum_alerts a LEFT JOIN alert_flags f ON f.chain=a.chain AND f.pool=a.pool"):
        px = [p for (p,) in q(db, "SELECT price_usd FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (chain, pool, sent)) if p]
        pk = ns["chart_peak"](db, chain, pool)
        if entry and px:
            out.append(([x for x in flags.split(",") if x], (px[-1] / entry - 1) * 100, (max(px + pk) / entry - 1) * 100))
    flagged = [o for o in out if o[0]]
    if not flagged:
        return ""
    rules = sorted({r for o in flagged for r in o[0]})
    groups = [("No trial flag", [o for o in out if not o[0]]), ("Any trial flag", flagged)]
    groups += [("Flag: " + r, [o for o in out if r in o[0]]) for r in rules]
    rows = []
    for name, g in groups:
        if not g:
            continue
        now = [o[1] for o in g]
        rows.append(f"<tr><td>{esc(name)}</td><td class=\"num\">{len(g)}</td>"
                    f"<td class=\"num\">{pct_html(statistics.median(now))}</td>"
                    f"<td class=\"num\">{sum(1 for x in now if x <= -50)}</td>"
                    f"<td class=\"num\">{sum(1 for o in g if o[2] >= 50)}</td></tr>")
    return ("<h2>Rules on trial</h2><div class=\"box scroll\"><table><tr><th>Group</th><th class=\"num\">Alerts</th>"
            "<th class=\"num\">Median now</th><th class=\"num\">Down 50%+</th><th class=\"num\">Hit +50%</th></tr>"
            + "".join(rows) + "</table></div><div class=\"sub\">These rules do not block alerts. They only flag coins "
            "they would have blocked, so we can see whether they help.</div>")


def daily_section():
    """Per day (Nigeria time): coins in profit and coins in loss, with the average multiple (x) on each side."""
    import time as _t
    db = ns["connect"]()
    q, esc = ns["q"], ns["esc"]
    alerts = q(db, "SELECT chain, pool, sent_at, price_usd FROM momentum_alerts WHERE sent_at >= ? ORDER BY sent_at", (ns["PAGE_START"],))
    days = {}
    for chain, pool, t0, entry in alerts:
        px = [p for (p,) in q(db, "SELECT price_usd FROM alert_prices WHERE chain=? AND pool=? AND ts>=? ORDER BY ts", (chain, pool, t0)) if p]
        if not entry or not px:
            continue
        day = _t.strftime("%a %d %b", _t.gmtime(t0 + 3600))
        pk = ns["chart_peak"](db, chain, pool)
        days.setdefault(day, []).append((px[-1] / entry, max(px + pk) / entry))
    if not days:
        return ""
    def tot(g):
        gain = sum(m - 1 for m, _b in g if m > 1)
        loss = sum(1 - m for m, _b in g if m < 1)
        return gain, loss
    def xs(v, sign, cls):
        if v == 0:
            return '<span class="muted">0.00x</span>'
        return f'<b class="{cls}">{sign}{v:.2f}x</b>'
    def cells(g):
        gain, loss = tot(g)
        net = gain - loss
        ncls = "up" if net > 0 else "down" if net < 0 else "muted"
        best = sum(max(b - 1, 0) for _m, b in g)
        return (f'<td class="num">{xs(gain, "+", "up")}</td><td class="num">{xs(loss, "-", "down")}</td>'
                f'<td class="num"><b class="{ncls}">{"+" if net > 0 else "-" if net < 0 else ""}{abs(net):.2f}x</b></td>'
                f'<td class="num">{xs(best, "+", "up")}</td>')
    rows, allm = [], []
    for day, g in reversed(list(days.items())):
        allm += g
        rows.append(f"<tr><td>{esc(day)}</td><td class=\"num\">{len(g)}</td>{cells(g)}</tr>")
    rows.append(f"<tr><td><b>Total</b></td><td class=\"num\"><b>{len(allm)}</b></td>{cells(allm)}</tr>")
    note = ("Each alert counts as 1x (one equal stake at the alert price). Profit = the gains added up over all coins that are up; "
            "loss = the drops added up over all coins that are down; net = profit minus loss. "
            "Example: +1.00x profit and -2.00x loss means -1.00x net, which is one stake lost across all the alerts. "
            "<b>Best point</b> = the profit if every coin had been sold at its highest price since the alert (the real chart high). That is the ceiling, not something you could realistically get on every coin. Profit, loss and net use the latest prices, so today's row keeps changing. Small sample: a trend, not proof. Days are in Nigeria time.")
    return ("<h2>Daily results</h2><div class=\"box scroll\"><table><tr><th>Day</th>"
            "<th class=\"num\">Alerts</th><th class=\"num\">Total profit</th>"
            "<th class=\"num\">Total loss</th><th class=\"num\">Net</th><th class=\"num\">Best point</th></tr>"
            + "".join(rows) + f"</table></div><div class=\"sub\">{note}</div>")


home_html = ns["home"]()
try:
    summ = summary_section()
except Exception as e:
    print("summary skipped:", type(e).__name__)
    summ = ""
try:
    summ = daily_section() + summ
except Exception as e:
    print("daily results skipped:", type(e).__name__)
if summ:
    home_html = home_html.replace("<h2>Alerted coins", summ + "<h2>Alerted coins", 1)
extra = ""
for fn in (shadow_section,):
    try:
        extra += fn()
    except Exception as e:
        print(fn.__name__, "skipped:", type(e).__name__)
if extra:
    home_html = home_html.replace('<div class="note">', extra + '<div class="note">', 1)
home_html = re.sub(r'href="/coin/([^"/]+)/([^"/]+)"', r'href="coin/\1-\2.html"', home_html)


def split_archive(h):
    """Move dead (down 70%+) or old (48h+) alerted coins into a collapsed 'Archived' section."""
    m = re.search(r'<div class="cards">(.*?</a>)</div>', h, flags=re.S)
    if not m:
        return h
    cards = re.findall(r'<a class="card".*?</a>', m.group(1), flags=re.S)
    active, old = [], []
    for c in cards:
        d = re.search(r'data-sent="(\d+)" data-latest="([^"]*)"', c)
        sent = int(d.group(1)) if d else 0
        latest = float(d.group(2)) if d and d.group(2) else None
        dead = latest is not None and latest <= -70
        stale = time.time() - sent > 48 * 3600
        (old if (dead or stale) else active).append(c)
    if not old:
        return h
    new = ('<div class="cards">' + "".join(active) + "</div>"
           f'<h2>Archived ({len(old)}): down 70%+ or older than 48 hours</h2>'
           '<details><summary class="muted">Show archived coins</summary>'
           '<div class="cards" style="margin-top:10px">' + "".join(old) + "</div></details>")
    return h[:m.start()] + new + h[m.end():]


home_html = split_archive(home_html)
open(f"{OUT}/index.html", "w", encoding="utf-8").write(finish(home_html))

db = ns["connect"]()
pools = ns["q"](db, "SELECT DISTINCT chain, pool FROM momentum_alerts WHERE sent_at >= ?", (ns["PAGE_START"],))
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
m = 0
for row in shadow_rows(db):
    try:
        open(f"{OUT}/coin/s-{row[0]}-{row[1]}.html", "w", encoding="utf-8").write(finish(skipped_page(row)))
        m += 1
    except Exception as e:
        print("skipped page failed:", row[2], type(e).__name__, str(e)[:80])
open(f"{OUT}/.nojekyll", "w").close()
# Friendly page for links that no longer exist (for example coins from before the page was cleared)
open(f"{OUT}/404.html", "w", encoding="utf-8").write(
    '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
    '<meta name="robots" content="noindex"><title>Token Scout</title>'
    '<style>body{font-family:system-ui,sans-serif;max-width:480px;margin:60px auto;padding:0 20px;line-height:1.5}'
    'a{display:inline-block;margin-top:14px;padding:10px 16px;background:#1a56db;color:#fff;border-radius:8px;text-decoration:none}</style>'
    '</head><body><h2>That page is no longer here</h2>'
    '<p>This coin page was removed when the page was cleared, or the address is slightly different. '
    'The main page always works.</p>'
    '<a href="/token-scout/">Open Token Scout</a></body></html>')
print(f"site built: index + {n} coin pages + {m} skipped-coin pages")
