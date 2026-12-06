"""A pool whose liquidity has collapsed to a few dollars is dead (a rug). Its last price is frozen and
can be absurd (fake spikes, $979M market cap). Record such rows as a dead pool: price ~0, market cap 0."""
DEAD_LIQ = 100        # dollars
DEAD_PRICE = 1e-15


def fix(price, fdv, liq, liq_present=True):
    if liq_present and liq is not None and liq < DEAD_LIQ:
        return DEAD_PRICE, 0.0, liq
    return price, fdv, liq


def attrs_row(a):
    """(price, fdv, liquidity) from a GeckoTerminal pool 'attributes' dict, with dead pools fixed."""
    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return 0.0
    present = a.get("reserve_in_usd") is not None
    return fix(num(a.get("base_token_price_usd")), num(a.get("fdv_usd")), num(a.get("reserve_in_usd")), present)
