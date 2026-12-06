"""A pool whose liquidity has collapsed to a few dollars is dead (a rug). Its last price is frozen and
can be absurd (fake spikes, $979M market cap). Record such rows as a dead pool: price ~0, market cap 0."""
DEAD_LIQ = 100        # dollars
DEAD_PRICE = 1e-15


def fix(price, fdv, liq, liq_present=True):
    if liq_present and liq is not None and liq < DEAD_LIQ:
        return DEAD_PRICE, 0.0, liq
    return price, fdv, liq


def attrs_row(a, db=None, table=None, chain=None):
    """(price, fdv, liquidity) from a GeckoTerminal pool 'attributes' dict.
    A pool counts as dead only if its liquidity COLLAPSED: it was at least $1,000 earlier and is now under $100."""
    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return 0.0
    present = a.get("reserve_in_usd") is not None
    if db is not None and present:
        try:
            prev = db.execute(f"SELECT MAX(liquidity) FROM {table} WHERE chain=? AND pool=?",
                              (chain, a.get("address"))).fetchone()[0] or 0
        except Exception:
            prev = 0
        if prev < 1000:
            present = False          # never had real liquidity: not a collapse, keep the raw price
    return fix(num(a.get("base_token_price_usd")), num(a.get("fdv_usd")), num(a.get("reserve_in_usd")), present)
