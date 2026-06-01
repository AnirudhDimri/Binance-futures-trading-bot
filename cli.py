#!/usr/bin/env python3
"""
Binance Futures Testnet Trading Bot — CLI entry point.

Usage examples
--------------
Place a MARKET BUY:
    python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

Place a LIMIT SELL:
    python cli.py place-order --symbol ETHUSDT --side SELL --type LIMIT \
        --quantity 0.01 --price 3500

Place a STOP_MARKET SELL (bonus):
    python cli.py place-order --symbol BTCUSDT --side SELL --type STOP_MARKET \
        --quantity 0.001 --stop-price 60000

List open orders:
    python cli.py open-orders --symbol BTCUSDT

Show account balance:
    python cli.py account
"""

from __future__ import annotations

import os
import sys
from decimal import Decimal
from typing import Optional

import click
from dotenv import load_dotenv

from bot.client import BinanceClient, BinanceAPIError
from bot.logging_config import setup_logging, get_logger
from bot.orders import place_order
from bot.validators import validate_order_params

load_dotenv()  # load .env if present

# ── logging ──────────────────────────────────────────────────────────────────
# Set up before any other code imports loggers.
setup_logging(os.getenv("LOG_LEVEL", "INFO"))
logger = get_logger(__name__)

# ── helpers ───────────────────────────────────────────────────────────────────

def _get_client() -> BinanceClient:
    """Build a BinanceClient from environment variables."""
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    api_secret = os.getenv("BINANCE_API_SECRET", "").strip()
    if not api_key or not api_secret:
        click.echo(
            click.style(
                "ERROR: BINANCE_API_KEY and BINANCE_API_SECRET must be set "
                "(env vars or .env file).",
                fg="red",
                bold=True,
            ),
            err=True,
        )
        sys.exit(1)
    return BinanceClient(api_key=api_key, api_secret=api_secret)


def _print_order_summary(params: dict) -> None:
    """Pretty-print the order request before sending."""
    click.echo()
    click.echo(click.style("─" * 50, fg="cyan"))
    click.echo(click.style("  ORDER REQUEST SUMMARY", fg="cyan", bold=True))
    click.echo(click.style("─" * 50, fg="cyan"))
    fields = [
        ("Symbol",     params["symbol"]),
        ("Side",       params["side"]),
        ("Type",       params["order_type"]),
        ("Quantity",   str(params["quantity"])),
        ("Price",      str(params["price"]) if params["price"] else "—"),
        ("Stop Price", str(params["stop_price"]) if params["stop_price"] else "—"),
    ]
    for label, value in fields:
        click.echo(f"  {label:<12}: {value}")
    click.echo(click.style("─" * 50, fg="cyan"))
    click.echo()


def _print_order_response(response: dict) -> None:
    """Pretty-print the key fields from an order response."""
    click.echo(click.style("─" * 50, fg="green"))
    click.echo(click.style("  ORDER RESPONSE", fg="green", bold=True))
    click.echo(click.style("─" * 50, fg="green"))

    fields = [
        ("Order ID",      response.get("orderId") or response.get("algoId", "—")),
        ("Client ID",     response.get("clientOrderId") or response.get("clientAlgoId", "—")),
        ("Symbol",        response.get("symbol", "—")),
        ("Side",          response.get("side", "—")),
        ("Type",          response.get("type") or response.get("orderType", "—")),
        ("Status",        response.get("status") or response.get("algoStatus", "—")),
        ("Orig Qty",      response.get("origQty") or response.get("quantity", "—")),
        ("Executed Qty",  response.get("executedQty", "—")),
        ("Avg Price",     response.get("avgPrice", "—")),
        ("Trigger Price", response.get("triggerPrice") or response.get("stopPrice", "—")),
        ("Price",         response.get("price", "—")),
        ("Time",          response.get("updateTime", "—")),
    ]
    for label, value in fields:
        click.echo(f"  {label:<14}: {value}")
    click.echo(click.style("─" * 50, fg="green"))
    click.echo()


# ── CLI group ─────────────────────────────────────────────────────────────────

@click.group()
@click.version_option("1.0.0", prog_name="trading-bot")
def cli() -> None:
    """Binance Futures Testnet Trading Bot."""


# ── place-order ───────────────────────────────────────────────────────────────

@cli.command("place-order")
@click.option("--symbol",     required=True,  help="Trading pair, e.g. BTCUSDT")
@click.option("--side",       required=True,  type=click.Choice(["BUY", "SELL"], case_sensitive=False), help="Order side")
@click.option("--type",       "order_type",   required=True, type=click.Choice(["MARKET", "LIMIT", "STOP_MARKET"], case_sensitive=False), help="Order type")
@click.option("--quantity",   required=True,  type=str, help="Order quantity (base asset)")
@click.option("--price",      default=None,   type=str, help="Limit price (required for LIMIT orders)")
@click.option("--stop-price", default=None,   type=str, help="Stop trigger price (required for STOP_MARKET)")
@click.option("--tif",        default="GTC",  type=click.Choice(["GTC", "IOC", "FOK"]), help="Time-in-force for LIMIT orders (default: GTC)")
@click.option("--dry-run",    is_flag=True,   help="Validate and print summary without sending the order")
def place_order_cmd(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str],
    stop_price: Optional[str],
    tif: str,
    dry_run: bool,
) -> None:
    """Place a Market, Limit, or Stop-Market order on Binance Futures Testnet."""

    # 1. Validate inputs
    try:
        params = validate_order_params(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValueError as exc:
        click.echo(click.style(f"Validation error: {exc}", fg="red", bold=True), err=True)
        logger.warning("Input validation failed: %s", exc)
        sys.exit(1)

    # 2. Print summary
    _print_order_summary(params)

    if dry_run:
        click.echo(click.style("DRY RUN — order not sent.", fg="yellow", bold=True))
        return

    # 3. Confirm with user (interactive mode only)
    if sys.stdin.isatty():
        if not click.confirm("Send this order?", default=True):
            click.echo("Aborted.")
            return

    # 4. Place the order
    client = _get_client()
    try:
        response = place_order(
            client=client,
            symbol=params["symbol"],
            side=params["side"],
            order_type=params["order_type"],
            quantity=params["quantity"],
            price=params["price"],
            stop_price=params["stop_price"],
            time_in_force=tif,
        )
    except BinanceAPIError as exc:
        click.echo(click.style(f"API Error: {exc}", fg="red", bold=True), err=True)
        logger.error("Order placement failed: %s", exc)
        sys.exit(1)
    except Exception as exc:
        click.echo(click.style(f"Unexpected error: {exc}", fg="red", bold=True), err=True)
        logger.exception("Unexpected error during order placement")
        sys.exit(1)

    # 5. Print response
    _print_order_response(response)
    click.echo(click.style("✓ Order placed successfully!", fg="green", bold=True))
    logger.info("Order placed successfully | orderId=%s status=%s",
                response.get("orderId") or response.get("algoId"),
                response.get("status") or response.get("algoStatus"))


# ── open-orders ───────────────────────────────────────────────────────────────

@cli.command("open-orders")
@click.option("--symbol", default=None, help="Filter by symbol (optional)")
def open_orders_cmd(symbol: Optional[str]) -> None:
    """List all open orders (optionally filtered by symbol)."""
    client = _get_client()
    try:
        orders = client.get_open_orders(symbol=symbol)
    except BinanceAPIError as exc:
        click.echo(click.style(f"API Error: {exc}", fg="red", bold=True), err=True)
        sys.exit(1)

    if not orders:
        click.echo("No open orders found.")
        return

    click.echo(click.style(f"\n  {len(orders)} open order(s):", fg="cyan", bold=True))
    click.echo(click.style("─" * 70, fg="cyan"))
    for o in orders:
        click.echo(
            f"  [{o.get('orderId')}] {o.get('symbol')} "
            f"{o.get('side')} {o.get('type')} "
            f"qty={o.get('origQty')} price={o.get('price')} "
            f"status={o.get('status')}"
        )
    click.echo(click.style("─" * 70, fg="cyan"))


# ── cancel-order ──────────────────────────────────────────────────────────────

@cli.command("cancel-order")
@click.option("--symbol",   required=True, help="Trading pair, e.g. BTCUSDT")
@click.option("--order-id", required=True, type=int, help="Order ID to cancel")
def cancel_order_cmd(symbol: str, order_id: int) -> None:
    """Cancel an open order by symbol and order ID."""
    client = _get_client()
    try:
        response = client.cancel_order(symbol=symbol.upper(), order_id=order_id)
        click.echo(click.style("✓ Order cancelled.", fg="green", bold=True))
        click.echo(f"  orderId={response.get('orderId')} status={response.get('status')}")
    except BinanceAPIError as exc:
        click.echo(click.style(f"API Error: {exc}", fg="red", bold=True), err=True)
        sys.exit(1)


# ── account ───────────────────────────────────────────────────────────────────

@cli.command("account")
def account_cmd() -> None:
    """Display futures account balances."""
    client = _get_client()
    try:
        data = client.get_account()
    except BinanceAPIError as exc:
        click.echo(click.style(f"API Error: {exc}", fg="red", bold=True), err=True)
        sys.exit(1)

    assets = [a for a in data.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
    click.echo(click.style("\n  ACCOUNT BALANCES", fg="cyan", bold=True))
    click.echo(click.style("─" * 50, fg="cyan"))
    if not assets:
        click.echo("  No assets with balance > 0.")
    for a in assets:
        click.echo(
            f"  {a['asset']:<8}  wallet={a['walletBalance']:<16} "
            f"unrealisedPnl={a['unrealizedProfit']}"
        )
    click.echo(click.style("─" * 50, fg="cyan"))


# ── price ─────────────────────────────────────────────────────────────────────

@cli.command("price")
@click.option("--symbol", default="BTCUSDT", help="Symbol to check (default: BTCUSDT)")
def price_cmd(symbol: str) -> None:
    """Check the current mark price of a symbol on the demo environment."""
    client = _get_client()
    try:
        price = client.get_price(symbol.upper())
        click.echo(f"\n  {symbol.upper()} mark price: " + click.style(price, fg="cyan", bold=True) + "\n")
    except BinanceAPIError as exc:
        click.echo(click.style(f"API Error: {exc}", fg="red"), err=True)
        sys.exit(1)


# ── entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    cli()
