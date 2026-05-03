# 🤖 Binance Futures Testnet Trading Bot

A clean, production-structured Python trading bot for the Binance USDT-M Futures Testnet.  
Places **Market**, **Limit**, and **Stop-Market** orders via a typed CLI with full logging and validation.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (auth, signing, HTTP)
│   ├── orders.py          # Order placement logic + OrderResult dataclass
│   ├── validators.py      # Input + exchange-filter validation
│   └── logging_config.py  # Rotating file + console logging setup
├── cli.py                 # argparse CLI entry point
├── logs/
│   └── trading_bot.log    # Auto-created on first run
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Clone / unzip the project

```bash
cd trading_bot
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Get Testnet API credentials

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with your GitHub account.
3. Click **API Key** → generate a new key pair.
4. Copy your **API Key** and **Secret**.

### 5. Export credentials as environment variables

```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
```

> **Windows (PowerShell):**
> ```powershell
> $env:BINANCE_API_KEY="your_api_key_here"
> $env:BINANCE_API_SECRET="your_api_secret_here"
> ```

---

## How to Run

All commands are issued via `python cli.py <subcommand> [options]`.

### Place a MARKET order

```bash
# Buy 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# Sell 0.1 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.1
```

### Place a LIMIT order

```bash
# Sell 0.01 BTC at $45,000
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 45000

# Buy 0.5 ETH at $2,000
python cli.py place --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.5 --price 2000
```

### Place a STOP-MARKET order *(bonus order type)*

```bash
# Sell 0.01 BTC if price drops to $42,000
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 42000
```

### Interactive mode *(bonus enhanced CLI UX)*

Guided step-by-step prompts — great for exploratory use:

```bash
python cli.py interactive
```

### Account balance summary

```bash
python cli.py account
```

### Enable verbose (DEBUG) logging to console

```bash
python cli.py --verbose place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

---

## Sample Output

```
────────────────────────────────────────────────────────
  ORDER REQUEST
────────────────────────────────────────────────────────
  Symbol             BTCUSDT
  Side               BUY
  Order Type         MARKET
  Quantity           0.01

────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────
  Order ID           4263547891
  Client Order ID    x-abc123market
  Symbol             BTCUSDT
  Side               BUY
  Type               MARKET
  Status             FILLED
  Original Qty       0.01
  Executed Qty       0.01
  Avg Fill Price     43521.60 USDT

  ✓ Order placed successfully!
────────────────────────────────────────────────────────
```

---

## Logging

Logs are written to `logs/trading_bot.log` (rotating, max 5 MB × 5 files).

Each log line includes: timestamp, level, module name, and message.

```
2025-07-14 10:02:11 | INFO     | bot.orders | Placing BUY MARKET order | symbol=BTCUSDT qty=0.01
2025-07-14 10:02:11 | DEBUG    | bot.client | → POST /fapi/v1/order | params={...}
2025-07-14 10:02:11 | DEBUG    | bot.client | ← HTTP 200 | body={...}
2025-07-14 10:02:11 | INFO     | bot.orders | Order placed successfully: orderId=4263547891 status=FILLED
```

Sample logs (MARKET + LIMIT + STOP_MARKET) are included in `logs/trading_bot.log`.

---

## Validation & Error Handling

The bot validates inputs at two levels:

| Layer | What it checks |
|---|---|
| **CLI / basic** | Side must be BUY/SELL, order type valid, quantity > 0, price required for LIMIT |
| **Exchange** | LOT_SIZE min/max/step, PRICE_FILTER tick size, MIN_NOTIONAL |

Error examples:

```bash
# Missing price for LIMIT
Error: Price is required for LIMIT orders.

# Quantity below minimum
Error: Quantity 0.001 is below minimum 0.01 for BTCUSDT.

# Wrong credentials
API error (code -2015): Invalid API-key, IP, or permissions for action.
```

---

## Assumptions

- Testnet only — base URL is hardcoded to `https://testnet.binancefuture.com`.
- Credentials are supplied via environment variables (no `.env` file to avoid accidental leaks).
- `LIMIT` orders use `timeInForce=GTC` (Good Till Cancelled) by default.
- `STOP_MARKET` is the bonus third order type; it acts as a stop-loss trigger.
- No position management or WebSocket streaming — this is a single-order CLI tool.

---

## Dependencies

| Package | Purpose |
|---|---|
| `requests` | HTTP client for Binance REST API |

No Binance SDK is used — all API calls are raw REST (easier to audit and port).
