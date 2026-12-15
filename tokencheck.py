"""tokencheck.py (read-only): market data + GoPlus security + top holders for one contract address (EVM)."""
import requests, sqlite3, time
CA = "0x2bd68F8d10a6D2DA6438f452aee034c0B3c89051"
d = requests.get(f"https://api.dexscreener.com/latest/dex/tokens/{CA}", timeout=25).json().get("pairs") or []
print("pairs found:", len(d))
for p in sorted(d, key=lambda x: -float((x.get("liquidity") or {}).get("usd") or 0))[:4]:
    pc = p.get("priceChange") or {}; tx = (p.get("txns") or {}).get("h1") or {}
    print(f"  {p['chainId']} {p['dexId']} {p['baseToken']['symbol']}/{p['quoteToken']['symbol']} pair {p['pairAddress']} | price ${p.get('priceUsd')} | mcap ${float(p.get('fdv') or 0):,.0f} | liq ${float((p.get('liquidity') or {}).get('usd') or 0):,.0f} | vol24 ${float((p.get('volume') or {}).get('h24') or 0):,.0f} | 1h {pc.get('h1')}% 6h {pc.get('h6')}% 24h {pc.get('h24')}% | 1h buys/sells {tx.get('buys')}/{tx.get('sells')} | created {time.strftime('%d %b %H:%M', time.gmtime((p.get('pairCreatedAt') or 0)/1000 + 3600)) if p.get('pairCreatedAt') else '?'} Lagos")
chains = {"ethereum": 1, "bsc": 56, "base": 8453}
cid = next((chains[p["chainId"]] for p in d if p["chainId"] in chains), 1)
r = (requests.get(f"https://api.gopluslabs.io/api/v1/token_security/{cid}", params={"contract_addresses": CA}, timeout=25).json().get("result") or {}).get(CA.lower()) or {}
if not r: print("no GoPlus data")
else:
    f = lambda k: r.get(k)
    print(f"GoPlus (chain {cid}): name {f('token_name')} | honeypot {f('is_honeypot')} | buy tax {f('buy_tax')} sell tax {f('sell_tax')} | open source {f('is_open_source')} | proxy {f('is_proxy')} | mintable {f('is_mintable')} | owner can change balance {f('owner_change_balance')} | hidden owner {f('hidden_owner')} | can take back ownership {f('can_take_back_ownership')} | transfer pausable {f('transfer_pausable')} | blacklist {f('is_blacklisted')} | cannot sell all {f('cannot_sell_all')} | trading cooldown {f('trading_cooldown')}")
    print(f"  holders {f('holder_count')} | creator {f('creator_address')} holds {float(f('creator_percent') or 0)*100:.2f}% | owner {f('owner_address')} holds {float(f('owner_percent') or 0)*100:.2f}% | total supply {f('total_supply')}")
    for i, h in enumerate((f("holders") or [])[:10], 1): print(f"   {i:2}. {h.get('address')} {float(h.get('percent') or 0)*100:6.2f}% contract {h.get('is_contract')} locked {h.get('is_locked')} tag {h.get('tag') or '-'}")
    for h in (f("lp_holders") or [])[:4]: print(f"   LP {h.get('address')} {float(h.get('percent') or 0)*100:6.2f}% locked {h.get('is_locked')} tag {h.get('tag') or '-'}")
db = sqlite3.connect("tokens.db")
for tb in ("candidates", "watch_alerts", "momentum_alerts"):
    try:
        n = db.execute(f"select count(*) from {tb} where pool in (%s)" % ",".join("?" * max(1, len(d))), [p["pairAddress"] for p in d] or [""]).fetchone()[0]
        print(f"scanner records in {tb}: {n}")
    except Exception as e: pass
try:
    import requests as _r
    j = _r.get("https://api.dexscreener.com/latest/dex/tokens/" + CA, timeout=20).json()
    for p in (j.get("pairs") or [])[:4]:
        print("PAIR:", p["chainId"], p["pairAddress"], p["baseToken"]["symbol"], "liq", (p.get("liquidity") or {}).get("usd"), "fdv", p.get("fdv"), "dex", p.get("dexId"), "created", p.get("pairCreatedAt"), "| site/social:", [x.get("url") for x in ((p.get("info") or {}).get("websites") or [])][:1], [x.get("url") for x in ((p.get("info") or {}).get("socials") or [])][:2])
except Exception as e: print("pairs err", e)
