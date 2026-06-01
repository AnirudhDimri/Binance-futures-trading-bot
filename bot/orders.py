"""
High-level order placement logic.

This module sits between the CLI layer and the raw BinanceClient.
It translates validated parameters into the exact API payload each
order type requires, then delegates to the client.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional

from .client import BinanceClient
from .logging_config import get_logger

logger = get_logger(__name__)


def _fmt(value: Optional[Decimal]) -> Optional[str]:
    """Convert Decimal to a plain string, stripping trailing zeros."""
    if value is None:
        return None
    return format(value.normalize(), "f")


def place_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
) -> Dict[str, Any]:
    """
    Place a MARKET order.

    Parameters
    ----------
    client:   Initialised BinanceClient.
    symbol:   Trading pair (e.g. BTCUSDT).
    side:     'BUY' or 'SELL'.
    quantity: Order quantity in base asset.
    """
    logger.info(
        "Preparing MARKET order | symbol=%s side=%s qty=%s",
        symbol, side, quantity,
    )
    return client.place_order(
        symbol=symbol,
        side=side,
        type="MARKET",
        quantity=_fmt(quantity),
    )


def place_limit_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    price: Decimal,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Place a LIMIT order.

    Parameters
    ----------
    client:        Initialised BinanceClient.
    symbol:        Trading pair.
    side:          'BUY' or 'SELL'.
    quantity:      Order quantity.
    price:         Limit price.
    time_in_force: GTC (default) | IOC | FOK.
    """
    logger.info(
        "Preparing LIMIT order | symbol=%s side=%s qty=%s price=%s tif=%s",
        symbol, side, quantity, price, time_in_force,
    )
    return client.place_order(
        symbol=symbol,
        side=side,
        type="LIMIT",
        quantity=_fmt(quantity),
        price=_fmt(price),
        timeInForce=time_in_force,
    )


def place_stop_market_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    quantity: Decimal,
    stop_price: Decimal,
) -> Dict[str, Any]:
    """
    Place a STOP_MARKET order (bonus order type).

    The order becomes a market order once the stop price is triggered.

    Parameters
    ----------
    client:     Initialised BinanceClient.
    symbol:     Trading pair.
    side:       'BUY' or 'SELL'.
    quantity:   Order quantity.
    stop_price: Trigger price.
    """
    logger.info(
        "Preparing STOP_MARKET order | symbol=%s side=%s qty=%s stopPrice=%s",
        symbol, side, quantity, stop_price,
    )
    return client.place_order(
        symbol=symbol,
        side=side,
        type="STOP_MARKET",
        quantity=_fmt(quantity),
        stopPrice=_fmt(stop_price),  # client.py renames this to triggerPrice for algo endpoint
    )


def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: Decimal,
    price: Optional[Decimal] = None,
    stop_price: Optional[Decimal] = None,
    time_in_force: str = "GTC",
) -> Dict[str, Any]:
    """
    Unified order dispatcher — routes to the correct order function
    based on order_type.

    Raises
    ------
    ValueError if an unsupported order_type is provided.
    """
    order_type = order_type.upper()

    if order_type == "MARKET":
        return place_market_order(client, symbol, side, quantity)

    if order_type == "LIMIT":
        if price is None:
            raise ValueError("Price is required for LIMIT orders.")
        return place_limit_order(client, symbol, side, quantity, price, time_in_force)

    if order_type == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("Stop price is required for STOP_MARKET orders.")
        return place_stop_market_order(client, symbol, side, quantity, stop_price)

    raise ValueError(f"Unsupported order type: {order_type}")
