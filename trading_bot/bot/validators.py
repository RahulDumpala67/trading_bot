"""
Input validation for trading bot CLI arguments.

Validates symbols, sides, order types, quantity, price, and exchange-level
filter rules (LOT_SIZE, PRICE_FILTER, MIN_NOTIONAL) so we give the user a
clear error before touching the network.
"""

from __future__ import annotations

import logging
from decimal import Decimal, InvalidOperation
from typing import Optional

logger = logging.getLogger(__name__)

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}


# ---------------------------------------------------------------------------
# Basic field validators
# ---------------------------------------------------------------------------

def validate_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if not s.isalnum():
        raise ValueError(f"Symbol must be alphanumeric, got: '{symbol}'")
    return s


def validate_side(side: str) -> str:
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValueError(f"Side must be one of {VALID_SIDES}, got: '{side}'")
    return s


def validate_order_type(order_type: str) -> str:
    t = order_type.strip().upper()
    if t not in VALID_ORDER_TYPES:
        raise ValueError(f"Order type must be one of {VALID_ORDER_TYPES}, got: '{order_type}'")
    return t


def validate_quantity(qty: str) -> Decimal:
    try:
        q = Decimal(str(qty))
    except InvalidOperation:
        raise ValueError(f"Quantity must be a valid number, got: '{qty}'")
    if q <= 0:
        raise ValueError(f"Quantity must be positive, got: {q}")
    return q


def validate_price(price: Optional[str], order_type: str) -> Optional[Decimal]:
    if order_type in ("LIMIT",):
        if price is None:
            raise ValueError("Price is required for LIMIT orders.")
        try:
            p = Decimal(str(price))
        except InvalidOperation:
            raise ValueError(f"Price must be a valid number, got: '{price}'")
        if p <= 0:
            raise ValueError(f"Price must be positive, got: {p}")
        return p
    if price is not None:
        logger.warning("Price is ignored for %s orders.", order_type)
    return None


def validate_stop_price(stop_price: Optional[str], order_type: str) -> Optional[Decimal]:
    if order_type == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("Stop price is required for STOP_MARKET orders.")
        try:
            sp = Decimal(str(stop_price))
        except InvalidOperation:
            raise ValueError(f"Stop price must be a valid number, got: '{stop_price}'")
        if sp <= 0:
            raise ValueError(f"Stop price must be positive, got: {sp}")
        return sp
    return None


# ---------------------------------------------------------------------------
# Exchange-filter validator (requires symbol info from exchangeInfo)
# ---------------------------------------------------------------------------

def _get_filter(symbol_info: dict, filter_type: str) -> Optional[dict]:
    for f in symbol_info.get("filters", []):
        if f["filterType"] == filter_type:
            return f
    return None


def _round_step(value: Decimal, step: Decimal) -> Decimal:
    """Round *value* down to the nearest multiple of *step*."""
    return (value // step) * step


def validate_against_exchange(
    symbol_info: dict,
    quantity: Decimal,
    price: Optional[Decimal],
    order_type: str,
) -> tuple[Decimal, Optional[Decimal]]:
    """
    Apply LOT_SIZE, PRICE_FILTER, and MIN_NOTIONAL filters from exchange info.

    Returns (adjusted_quantity, adjusted_price) rounded to exchange precision.
    Raises ValueError on violations.
    """
    # --- LOT_SIZE ---
    lot = _get_filter(symbol_info, "LOT_SIZE")
    if lot:
        min_qty = Decimal(lot["minQty"])
        max_qty = Decimal(lot["maxQty"])
        step = Decimal(lot["stepSize"])
        quantity = _round_step(quantity, step)
        if quantity < min_qty:
            raise ValueError(
                f"Quantity {quantity} is below minimum {min_qty} for {symbol_info['symbol']}."
            )
        if quantity > max_qty:
            raise ValueError(
                f"Quantity {quantity} exceeds maximum {max_qty} for {symbol_info['symbol']}."
            )

    # --- PRICE_FILTER (LIMIT orders only) ---
    if price is not None:
        pf = _get_filter(symbol_info, "PRICE_FILTER")
        if pf:
            min_price = Decimal(pf["minPrice"])
            max_price = Decimal(pf["maxPrice"])
            tick = Decimal(pf["tickSize"])
            price = _round_step(price, tick)
            if price < min_price:
                raise ValueError(
                    f"Price {price} is below minimum {min_price}."
                )
            if max_price > 0 and price > max_price:
                raise ValueError(
                    f"Price {price} exceeds maximum {max_price}."
                )

    # --- MIN_NOTIONAL (LIMIT orders only) ---
    if price is not None and order_type == "LIMIT":
        mn = _get_filter(symbol_info, "MIN_NOTIONAL")
        if mn:
            notional = quantity * price
            min_notional = Decimal(mn.get("notional", mn.get("minNotional", "0")))
            if notional < min_notional:
                raise ValueError(
                    f"Order notional {notional:.4f} USDT is below minimum {min_notional} USDT."
                )

    return quantity, price
