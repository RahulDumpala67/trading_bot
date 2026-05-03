"""
Binance Futures Testnet client — handles auth, request signing, and raw API calls.
"""

import hashlib
import hmac
import time
import logging
from typing import Any, Optional
from urllib.parse import urlencode

import requests

logger = logging.getLogger(__name__)

TESTNET_BASE_URL = "https://testnet.binancefuture.com"


class BinanceClientError(Exception):
    """Raised when the Binance API returns a non-2xx response or a known error body."""

    def __init__(self, message: str, code: Optional[int] = None, status_code: Optional[int] = None):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


class BinanceFuturesClient:
    """
    Thin, reusable wrapper around Binance USDT-M Futures Testnet REST API.

    Responsibilities:
    - Sign every private request with HMAC-SHA256.
    - Attach API key header.
    - Surface clean exceptions for HTTP / API-level errors.
    - Log every request and response at DEBUG level; errors at ERROR level.
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = TESTNET_BASE_URL):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({"X-MBX-APIKEY": self.api_key})

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        """Add timestamp + HMAC-SHA256 signature to a param dict (mutates copy)."""
        params = dict(params)
        params["timestamp"] = int(time.time() * 1000)
        query_string = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[dict] = None,
        signed: bool = False,
    ) -> Any:
        url = f"{self.base_url}{path}"
        params = params or {}
        if signed:
            params = self._sign(params)

        logger.debug("→ %s %s | params=%s", method.upper(), url, {k: v for k, v in params.items() if k != "signature"})

        try:
            response = self.session.request(method, url, params=params, timeout=10)
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network error reaching %s: %s", url, exc)
            raise BinanceClientError(f"Network error: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Request to %s timed out.", url)
            raise BinanceClientError("Request timed out.") from exc

        logger.debug("← HTTP %s | body=%s", response.status_code, response.text[:500])

        try:
            data = response.json()
        except ValueError:
            logger.error("Non-JSON response (HTTP %s): %s", response.status_code, response.text[:200])
            raise BinanceClientError(f"Non-JSON response (HTTP {response.status_code})")

        if not response.ok or (isinstance(data, dict) and "code" in data and data["code"] < 0):
            code = data.get("code") if isinstance(data, dict) else None
            msg = data.get("msg", str(data)) if isinstance(data, dict) else str(data)
            logger.error("API error %s (HTTP %s): %s", code, response.status_code, msg)
            raise BinanceClientError(msg, code=code, status_code=response.status_code)

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_exchange_info(self) -> dict:
        """Fetch exchange info (symbol rules, filters, precision)."""
        return self._request("GET", "/fapi/v1/exchangeInfo")

    def get_symbol_info(self, symbol: str) -> dict:
        """Return the exchangeInfo entry for *symbol* or raise ValueError."""
        info = self.get_exchange_info()
        for s in info["symbols"]:
            if s["symbol"] == symbol.upper():
                return s
        raise ValueError(f"Symbol '{symbol}' not found on Binance Futures Testnet.")

    def place_order(self, **params) -> dict:
        """
        POST /fapi/v1/order — place a new order.

        All keyword args are forwarded as query params (signed).
        Required by caller: symbol, side, type, quantity, [price, timeInForce].
        """
        return self._request("POST", "/fapi/v1/order", params=params, signed=True)

    def get_account_info(self) -> dict:
        """Fetch account balance / position summary (signed)."""
        return self._request("GET", "/fapi/v2/account", signed=True)
