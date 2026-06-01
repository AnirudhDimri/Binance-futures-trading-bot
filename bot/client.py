"""
Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamp / recvWindow management
  - HTTP session with retries
  - Structured request/response logging
  - Mapping API error codes to friendly messages
"""

from __future__ import annotations

import hashlib
import hmac
import time
import urllib.parse
from typing import Any, Dict, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .logging_config import get_logger

logger = get_logger(__name__)

BASE_URL = "https://demo-fapi.binance.com"

# Order types that require the Algo endpoint on demo-fapi
_ALGO_ORDER_TYPES = {"STOP_MARKET", "TAKE_PROFIT_MARKET", "TRAILING_STOP_MARKET"}

# Binance error codes worth special-casing
_BINANCE_ERROR_MAP: Dict[int, str] = {
    -1003: "Rate limit exceeded. Slow down requests.",
    -1013: "Invalid quantity or price precision.",
    -1021: "Timestamp out of sync with server.",
    -1100: "Invalid characters in parameter.",
    -1111: "Price precision exceeds the allowed limit.",
    -1115: "Invalid timeInForce.",
    -1116: "Invalid order type.",
    -1117: "Invalid side.",
    -2010: "New order rejected — insufficient margin or invalid params.",
    -2011: "Cancel rejected — order not found or already filled.",
}


class BinanceAPIError(Exception):
    """Raised when the Binance REST API returns an error payload."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        friendly = _BINANCE_ERROR_MAP.get(code, "")
        detail = f" ({friendly})" if friendly else ""
        super().__init__(f"[{code}] {message}{detail}")


class BinanceClient:
    """
    Thin wrapper around the Binance Futures Testnet REST API.

    Parameters
    ----------
    api_key:    Your testnet API key.
    api_secret: Your testnet API secret.
    recv_window: Maximum milliseconds the server will accept the request (default 5000).
    timeout:     HTTP timeout in seconds (default 10).
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        recv_window: int = 5000,
        timeout: int = 10,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("API key and secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret.encode()
        self._recv_window = recv_window
        self._timeout = timeout
        self._session = self._build_session()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_session() -> requests.Session:
        """Create an HTTP session with automatic retries on transient errors."""
        session = requests.Session()
        retry = Retry(
            total=3,
            backoff_factor=0.5,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET", "POST", "DELETE"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _sign(self, params: Dict[str, Any]) -> str:
        """Return the HMAC-SHA256 hex signature for the given params dict."""
        query_string = urllib.parse.urlencode(params)
        return hmac.new(self._api_secret, query_string.encode(), hashlib.sha256).hexdigest()

    def _base_params(self) -> Dict[str, Any]:
        """Return timestamp + recvWindow that must accompany every signed request."""
        return {
            "timestamp": int(time.time() * 1000),
            "recvWindow": self._recv_window,
        }

    def _headers(self) -> Dict[str, str]:
        return {"X-MBX-APIKEY": self._api_key}

    def _handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """Parse the response, raise BinanceAPIError on API-level errors."""
        logger.debug("HTTP %s %s", response.status_code, response.url)
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return {}

        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            code = data["code"]
            msg = data.get("msg", "Unknown error")
            logger.error("API error — code=%s msg=%s", code, msg)
            raise BinanceAPIError(code, msg)

        response.raise_for_status()
        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_server_time(self) -> int:
        """Return Binance server time in milliseconds (unsigned endpoint)."""
        resp = self._session.get(
            f"{BASE_URL}/fapi/v1/time",
            timeout=self._timeout,
        )
        data = self._handle_response(resp)
        return data["serverTime"]

    def get_exchange_info(self) -> Dict[str, Any]:
        """Return full exchange information (symbols, filters, etc.)."""
        resp = self._session.get(
            f"{BASE_URL}/fapi/v1/exchangeInfo",
            timeout=self._timeout,
        )
        return self._handle_response(resp)

    def get_account(self) -> Dict[str, Any]:
        """Return futures account details (balances, positions)."""
        params = self._base_params()
        params["signature"] = self._sign(params)
        logger.debug("GET /fapi/v2/account params=%s", {k: v for k, v in params.items() if k != "signature"})
        resp = self._session.get(
            f"{BASE_URL}/fapi/v2/account",
            headers=self._headers(),
            params=params,
            timeout=self._timeout,
        )
        return self._handle_response(resp)

    def place_order(self, **order_params: Any) -> Dict[str, Any]:
        """
        Place a new futures order.

        Keyword arguments are passed directly to POST /fapi/v1/order.
        Required keys: symbol, side, type, quantity.
        Optional keys: price, timeInForce, stopPrice, etc.
        """
        # STOP_MARKET and similar types require the Algo endpoint
        # Binance migrated conditional orders to /fapi/v1/algoOrder from 2025-12-09
        order_type = order_params.get("type", "").upper()
        if order_type in _ALGO_ORDER_TYPES:
            endpoint = f"{BASE_URL}/fapi/v1/algoOrder"
            order_params["algoType"] = "CONDITIONAL"
            # Algo endpoint uses triggerPrice only — remove stopPrice to avoid confusion
            if "stopPrice" in order_params:
                order_params["triggerPrice"] = order_params.pop("stopPrice")
            logger.debug("Routing %s to algo endpoint with algoType=CONDITIONAL", order_type)
        else:
            endpoint = f"{BASE_URL}/fapi/v1/order"

        # Build params and sign AFTER all fields (including algoType) are set
        params = self._base_params()
        params.update(order_params)
        params["signature"] = self._sign(params)

        # Log without the secret signature value in plain sight
        loggable = {k: v for k, v in params.items() if k != "signature"}
        logger.info("Placing order — params=%s", loggable)

        resp = self._session.post(
            endpoint,
            headers=self._headers(),
            params=params,
            timeout=self._timeout,
        )
        data = self._handle_response(resp)
        logger.info("Order response — %s", data)
        return data

    def cancel_order(self, symbol: str, order_id: int) -> Dict[str, Any]:
        """Cancel an open order by symbol and orderId."""
        params = self._base_params()
        params.update({"symbol": symbol, "orderId": order_id})
        params["signature"] = self._sign(params)
        logger.info("Cancelling order — symbol=%s orderId=%s", symbol, order_id)
        resp = self._session.delete(
            f"{BASE_URL}/fapi/v1/order",
            headers=self._headers(),
            params=params,
            timeout=self._timeout,
        )
        data = self._handle_response(resp)
        logger.info("Cancel response — %s", data)
        return data

    def get_price(self, symbol: str) -> str:
        """Return the latest mark price for a symbol."""
        resp = self._session.get(
            f"{BASE_URL}/fapi/v1/premiumIndex",
            params={"symbol": symbol},
            timeout=self._timeout,
        )
        data = self._handle_response(resp)
        return data.get("markPrice", data.get("price", "unknown"))

    def get_open_orders(self, symbol: Optional[str] = None) -> list:
        """Return all open orders, optionally filtered by symbol."""
        params = self._base_params()
        if symbol:
            params["symbol"] = symbol
        params["signature"] = self._sign(params)
        resp = self._session.get(
            f"{BASE_URL}/fapi/v1/openOrders",
            headers=self._headers(),
            params=params,
            timeout=self._timeout,
        )
        return self._handle_response(resp)

