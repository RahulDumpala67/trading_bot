"""
Order placement logic — sits between the CLI and the raw Binance client.

Each function:
  1. Validates inputs against exchange rules.
  2. Builds the exact parameter map Binance expects.
  3. Delegates the network call to BinanceFuturesClient.
  4. Returns a structured OrderResult for the CLI to display.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .client import BinanceFuturesClient, BinanceClientError
from .validators import (
    validate_symbol,
    validate_side,
    validate_order_type,
    validate_quantity,
    validate_price,
    validate_stop_price,
    validate_against_exchange,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------

@dataclass
class OrderResult:
    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    avg_price: Optional[str] = None
    price: Optional[str] = None
    raw_response: dict = field(default_factory=dict)
    error_message: Optional[str] = None

    @classmethod
    def from_api_response(cls, data: dict) -> "OrderResult":
        avg = data.get("avgPrice", "0")
        return cls(
            success=True,
            order_id=data.get("orderId"),
            client_order_id=data.get("clientOrderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            status=data.get("status"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            avg_price=avg if avg != "0" else None,
            price=data.get("price"),
            raw_response=data,
        )

    @classmethod
    def from_error(cls, message: str) -> "OrderResult":
        return cls(success=False, error_message=message)


# ---------------------------------------------------------------------------
# Order placement helpers
# ---------------------------------------------------------------------------

def _fetch_symbol_info(client: BinanceFuturesClient, symbol: str) -> dict:
    try:
        return client.get_symbol_info(symbol)
    except ValueError as exc:
        raise ValueError(str(exc)) from exc
    except BinanceClientError as exc:
        raise BinanceClientError(str(exc)) from exc


def place_order(
    client: BinanceFuturesClient,
    *,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
) -> OrderResult:
    """
    Unified order placement entry point.

    Validates all inputs, applies exchange filters, builds the Binance param
    payload, and returns an OrderResult.
    """
    # --- Basic validation ---
    try:
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        order_type = validate_order_type(order_type)
        qty_decimal = validate_quantity(quantity)
        price_decimal = validate_price(price, order_type)
        stop_price_decimal = validate_stop_price(stop_price, order_type)
    except ValueError as exc:
        logger.warning("Input validation failed: %s", exc)
        return OrderResult.from_error(str(exc))

    # --- Exchange-level filter validation ---
    try:
        symbol_info = _fetch_symbol_info(client, symbol)
        qty_decimal, price_decimal = validate_against_exchange(
            symbol_info, qty_decimal, price_decimal, order_type
        )
    except (ValueError, BinanceClientError) as exc:
        logger.warning("Exchange validation failed: %s", exc)
        return OrderResult.from_error(str(exc))

    # --- Build params ---
    params: dict = {
        "symbol": symbol,
        "side": side,
        "type": order_type,
        "quantity": str(qty_decimal.normalize()),
    }

    if order_type == "LIMIT":
        params["price"] = str(price_decimal.normalize())
        params["timeInForce"] = "GTC"

    if order_type == "STOP_MARKET" and stop_price_decimal is not None:
        params["stopPrice"] = str(stop_price_decimal.normalize())

    # --- Log the summary before sending ---
    logger.info(
        "Placing %s %s order | symbol=%s qty=%s%s",
        side,
        order_type,
        symbol,
        params["quantity"],
        f" price={params.get('price', '')}" if "price" in params else "",
    )

    # --- API call ---
    try:
        response = client.place_order(**params)
        logger.info("Order placed successfully: orderId=%s status=%s", response.get("orderId"), response.get("status"))
        return OrderResult.from_api_response(response)
    except BinanceClientError as exc:
        logger.error("Order placement failed (code=%s): %s", exc.code, exc)
        return OrderResult.from_error(f"API error (code {exc.code}): {exc}")
    except Exception as exc:
        logger.error("Unexpected error during order placement: %s", exc, exc_info=True)
        return OrderResult.from_error(f"Unexpected error: {exc}")
