#!/usr/bin/env python3
"""
cli.py — Command-line interface for the Binance Futures Testnet trading bot.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
  python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 50000
  python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 45000
  python cli.py interactive
  python cli.py account
"""

import argparse
import os
import sys
from pathlib import Path
from typing import Optional

# Allow running as `python cli.py` from the project root
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bot.client import BinanceFuturesClient, BinanceClientError
from bot.logging_config import setup_logging
from bot.orders import place_order, OrderResult

import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Pretty printing helpers
# ---------------------------------------------------------------------------

RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
RED = "\033[91m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
DIM = "\033[2m"


def _c(text: str, color: str) -> str:
    """Wrap text in ANSI color if stdout is a TTY."""
    if sys.stdout.isatty():
        return f"{color}{text}{RESET}"
    return text


def _header(title: str) -> None:
    line = "─" * 56
    print(f"\n{_c(line, CYAN)}")
    print(f"  {_c(title, BOLD)}")
    print(f"{_c(line, CYAN)}")


def _print_request_summary(symbol, side, order_type, quantity, price=None, stop_price=None):
    _header("ORDER REQUEST")
    print(f"  {'Symbol':<18} {_c(symbol, BOLD)}")
    print(f"  {'Side':<18} {_c(side, GREEN if side == 'BUY' else RED)}")
    print(f"  {'Order Type':<18} {order_type}")
    print(f"  {'Quantity':<18} {quantity}")
    if price:
        print(f"  {'Limit Price':<18} {price} USDT")
    if stop_price:
        print(f"  {'Stop Price':<18} {stop_price} USDT")
    print()


def _print_order_result(result: OrderResult) -> None:
    if result.success:
        _header("ORDER RESPONSE")
        print(f"  {'Order ID':<18} {_c(str(result.order_id), BOLD)}")
        print(f"  {'Client Order ID':<18} {result.client_order_id}")
        print(f"  {'Symbol':<18} {result.symbol}")
        print(f"  {'Side':<18} {_c(result.side, GREEN if result.side == 'BUY' else RED)}")
        print(f"  {'Type':<18} {result.order_type}")
        print(f"  {'Status':<18} {_c(result.status, YELLOW)}")
        print(f"  {'Original Qty':<18} {result.orig_qty}")
        print(f"  {'Executed Qty':<18} {result.executed_qty}")
        if result.avg_price and result.avg_price != "0":
            print(f"  {'Avg Fill Price':<18} {result.avg_price} USDT")
        if result.price and result.price != "0":
            print(f"  {'Limit Price':<18} {result.price} USDT")
        print()
        print(f"  {_c('✓ Order placed successfully!', GREEN)}")
    else:
        _header("ORDER FAILED")
        print(f"  {_c('✗ ' + (result.error_message or 'Unknown error'), RED)}")

    print(f"{_c('─' * 56, CYAN)}\n")


# ---------------------------------------------------------------------------
# Client factory
# ---------------------------------------------------------------------------

def _build_client() -> BinanceFuturesClient:
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        print(
            _c(
                "\nError: BINANCE_API_KEY and BINANCE_API_SECRET environment variables must be set.\n"
                "  export BINANCE_API_KEY=your_key\n"
                "  export BINANCE_API_SECRET=your_secret\n",
                RED,
            )
        )
        sys.exit(1)

    return BinanceFuturesClient(api_key=api_key, api_secret=api_secret)


# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------

def cmd_place(args: argparse.Namespace) -> None:
    """Handle the `place` sub-command."""
    _print_request_summary(
        symbol=args.symbol,
        side=args.side.upper(),
        order_type=args.type.upper(),
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
    )

    client = _build_client()
    result = place_order(
        client,
        symbol=args.symbol,
        side=args.side,
        order_type=args.type,
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
    )

    _print_order_result(result)
    sys.exit(0 if result.success else 1)


def cmd_account(args: argparse.Namespace) -> None:
    """Handle the `account` sub-command — show balance summary."""
    client = _build_client()
    try:
        info = client.get_account_info()
        _header("ACCOUNT SUMMARY")
        print(f"  {'Total Wallet Balance':<26} {info.get('totalWalletBalance', 'N/A')} USDT")
        print(f"  {'Total Unrealized PnL':<26} {info.get('totalUnrealizedProfit', 'N/A')} USDT")
        print(f"  {'Total Margin Balance':<26} {info.get('totalMarginBalance', 'N/A')} USDT")
        print(f"  {'Available Balance':<26} {info.get('availableBalance', 'N/A')} USDT")
        print(f"{_c('─' * 56, CYAN)}\n")
    except BinanceClientError as exc:
        print(_c(f"\nAPI Error: {exc}\n", RED))
        sys.exit(1)


def cmd_interactive(args: argparse.Namespace) -> None:
    """Interactive guided order entry — bonus enhanced CLI UX."""
    _header("INTERACTIVE ORDER PLACEMENT")
    print("  Answer the prompts below. Press Ctrl+C to cancel.\n")

    def _prompt(label: str, default: Optional[str] = None) -> str:
        suffix = f" [{default}]" if default else ""
        val = input(f"  {label}{suffix}: ").strip()
        return val or default or ""

    def _choose(label: str, options: list[str]) -> str:
        opts_str = " / ".join(f"{_c(o, BOLD)}" for o in options)
        while True:
            val = input(f"  {label} ({opts_str}): ").strip().upper()
            if val in [o.upper() for o in options]:
                return val
            print(_c(f"    ✗ Please enter one of: {', '.join(options)}", RED))

    try:
        symbol = _prompt("Symbol (e.g. BTCUSDT)", "BTCUSDT").upper()
        side = _choose("Side", ["BUY", "SELL"])
        order_type = _choose("Order Type", ["MARKET", "LIMIT", "STOP_MARKET"])
        quantity = _prompt("Quantity")

        price = None
        stop_price = None
        if order_type == "LIMIT":
            price = _prompt("Limit Price (USDT)")
        elif order_type == "STOP_MARKET":
            stop_price = _prompt("Stop Price (USDT)")

        print()
        _print_request_summary(symbol, side, order_type, quantity, price, stop_price)

        confirm = input("  Confirm order? [y/N]: ").strip().lower()
        if confirm not in ("y", "yes"):
            print(_c("\n  Order cancelled.\n", YELLOW))
            return

        client = _build_client()
        result = place_order(
            client,
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
        _print_order_result(result)

    except KeyboardInterrupt:
        print(_c("\n\n  Cancelled by user.\n", YELLOW))


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description="Binance Futures Testnet Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Market BUY
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  # Limit SELL
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 2000

  # Stop-Market SELL (bonus order type)
  python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 45000

  # Interactive guided mode (bonus UX)
  python cli.py interactive

  # Account balance
  python cli.py account
        """,
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable DEBUG output on console.")

    subs = parser.add_subparsers(dest="command", required=True)

    # --- place ---
    place_p = subs.add_parser("place", help="Place a single order.")
    place_p.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    place_p.add_argument("--side", required=True, choices=["BUY", "SELL", "buy", "sell"], help="BUY or SELL")
    place_p.add_argument("--type", required=True,
                         choices=["MARKET", "LIMIT", "STOP_MARKET",
                                  "market", "limit", "stop_market"],
                         help="Order type: MARKET | LIMIT | STOP_MARKET")
    place_p.add_argument("--quantity", required=True, help="Order quantity (base asset)")
    place_p.add_argument("--price", default=None, help="Limit price (required for LIMIT orders)")
    place_p.add_argument("--stop-price", default=None, dest="stop_price",
                         help="Stop trigger price (required for STOP_MARKET orders)")
    place_p.set_defaults(func=cmd_place)

    # --- account ---
    acc_p = subs.add_parser("account", help="Show account balance summary.")
    acc_p.set_defaults(func=cmd_account)

    # --- interactive ---
    int_p = subs.add_parser("interactive", help="Guided interactive order entry (bonus UX mode).")
    int_p.set_defaults(func=cmd_interactive)

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    setup_logging(verbose=getattr(args, "verbose", False))
    logger.debug("CLI args: %s", vars(args))
    args.func(args)


if __name__ == "__main__":
    main()
