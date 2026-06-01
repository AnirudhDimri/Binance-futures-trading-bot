"""
Input validation helpers for order parameters.
All validators raise ValueError with a human-readable message on failure.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Binance symbol: 1–20 uppercase letters/digits
_SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,20}$")


def validate_symbol(symbol: str) -> str:
    """Return the normalised symbol or raise ValueError."""
    symbol = symbol.strip().upper()
    if not _SYMBOL_RE.match(symbol):
        raise ValueError(
            f"Invalid symbol '{symbol}'. "
            "Expected 2–20 uppercase letters/digits (e.g. BTCUSDT)."
        )
    return symbol


def validate_side(side: str) -> str:
    """Return the normalised side (BUY/SELL) or raise ValueError."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Return the normalised order type or raise ValueError."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return order_type


def validate_quantity(quantity: str | float) -> Decimal:
    """Return a positive Decimal quantity or raise ValueError."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Invalid quantity '{quantity}'. Must be a positive number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {qty}.")
    return qty


def validate_price(price: Optional[str | float]) -> Optional[Decimal]:
    """Return a positive Decimal price or None (allowed for MARKET orders)."""
    if price is None:
        return None
    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Invalid price '{price}'. Must be a positive number.")
    if p <= 0:
        raise ValueError(f"Price must be greater than zero, got {p}.")
    return p


def validate_stop_price(stop_price: Optional[str | float]) -> Optional[Decimal]:
    """Validate stop price used in STOP_MARKET orders."""
    return validate_price(stop_price)  # same rules


def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: Optional[str | float] = None,
    stop_price: Optional[str | float] = None,
) -> dict:
    """
    Validate all order parameters together and return a clean dict.

    Raises ValueError for any validation failure.
    """
    symbol = validate_symbol(symbol)
    side = validate_side(side)
    order_type = validate_order_type(order_type)
    qty = validate_quantity(quantity)
    px = validate_price(price)
    sp = validate_stop_price(stop_price)

    # Cross-field rules
    if order_type == "LIMIT" and px is None:
        raise ValueError("Price is required for LIMIT orders.")
    if order_type == "STOP_MARKET" and sp is None:
        raise ValueError("Stop price (--stop-price) is required for STOP_MARKET orders.")

    return {
        "symbol": symbol,
        "side": side,
        "order_type": order_type,
        "quantity": qty,
        "price": px,
        "stop_price": sp,
    }
