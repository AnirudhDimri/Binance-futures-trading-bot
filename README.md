# Binance Futures Trading Bot

A Python CLI for placing orders on Binance Futures Demo Trading (USDT-M). Supports Market, Limit, and Stop-Market orders with structured logging and error handling.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── client.py          # Binance REST client
│   ├── orders.py          # Order placement logic
│   ├── validators.py      # Input validation
│   └── logging_config.py  # Logging setup
├── logs/
│   └── trading_bot.log    # Auto-created log file
├── cli.py                 # CLI entry point
├── .env.example           # Credential template
├── requirements.txt
└── README.md
```

---

## Setup

### 1 — Get API Credentials

1. Log in to [binance.com](https://binance.com)
2. Switch to **Demo Trading** mode
3. Go to **Account → API Management**
4. Click **Create API** and copy your API Key and Secret

### 2 — Install

```bash
pip install -r requirements.txt
```

### 3 — Configure

Copy `.env.example` to `.env` and fill in your keys:

```env
BINANCE_API_KEY=your_api_key_here
BINANCE_API_SECRET=your_secret_key_here
LOG_LEVEL=INFO
```

---

## Commands

### Place a MARKET order
```bash
python cli.py place-order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a LIMIT order
```bash
python cli.py place-order --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 50000
```

### Place a STOP_MARKET order
```bash
python cli.py place-order --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 70000
```

> For SELL stop, price must be **below** current market price. For BUY stop, price must be **above**.

### Other commands
```bash
python cli.py price                          # Check current BTC price
python cli.py price --symbol ETHUSDT        # Check any symbol price
python cli.py open-orders                   # List all open orders
python cli.py open-orders --symbol BTCUSDT  # Filter by symbol
python cli.py cancel-order --symbol BTCUSDT --order-id 123456
python cli.py account                       # Show account balances
python cli.py place-order --help            # Show all options
```

### Dry run (no order sent)
```bash
python cli.py place-order --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 50000 --dry-run
```

---

## Notes

- Uses `https://demo-fapi.binance.com` — demo credentials only, no real money
- STOP_MARKET orders are routed to Binance's Algo endpoint (`/fapi/v1/algoOrder`) automatically, as required by Binance since December 2025
- Logs are written to `logs/trading_bot.log` (rotating, up to 5 × 5 MB)
- Set `LOG_LEVEL=DEBUG` in `.env` for full request/response details

---


## Example Output

### Successful MARKET order

```
──────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
──────────────────────────────────────────────────
  Symbol      : BTCUSDT
  Side        : BUY
  Type        : MARKET
  Quantity    : 0.001
  Price       : —
  Stop Price  : —
──────────────────────────────────────────────────

Send this order? [Y/n]: Y

──────────────────────────────────────────────────
  ORDER RESPONSE
──────────────────────────────────────────────────
  Order ID      : 13688267862
  Client ID     : unH1Ye9nDSG57SbTaTrTky
  Symbol        : BTCUSDT
  Side          : BUY
  Type          : MARKET
  Status        : NEW
  Orig Qty      : 0.0010
  Executed Qty  : 0.0000
  Avg Price     : —
  Price         : 0.00
  Time          : 1780311178237
──────────────────────────────────────────────────

✓ Order placed successfully!
```

### Successful STOP_MARKET order

```
──────────────────────────────────────────────────
  ORDER RESPONSE
──────────────────────────────────────────────────
  Order ID      : 1000000092650072
  Client ID     : jMX285u5dCzYxruIv7B7Ti
  Symbol        : BTCUSDT
  Side          : SELL
  Type          : STOP_MARKET
  Status        : NEW
  Orig Qty      : 0.0010
  Trigger Price : 70000.00
  Price         : 0.00
  Time          : 1780314390191
──────────────────────────────────────────────────

✓ Order placed successfully!
```

### Validation error

```
Validation error: Price is required for LIMIT orders.
```

---

## Logging

All activity is written to `logs/trading_bot.log` (rotating, up to 5 × 5 MB).

```
2026-06-01 17:09:15 | INFO     | bot.orders | Preparing STOP_MARKET order | symbol=BTCUSDT side=SELL qty=0.001 stopPrice=70000
2026-06-01 17:09:15 | INFO     | bot.client | Placing order — params={...}
2026-06-01 17:09:17 | INFO     | bot.client | Order response — {algoId: 1000000092650072, algoStatus: NEW, ...}
2026-06-01 17:09:17 | INFO     | __main__   | Order placed successfully | orderId=1000000092650072 status=NEW
```

Set `LOG_LEVEL=DEBUG` in `.env` to see full request/response details.

---


## Architecture

| Layer | File | Responsibility |
|---|---|---|
| CLI | `cli.py` | Argument parsing, user prompts, formatted output |
| Orders | `bot/orders.py` | Translates validated params → API payload per order type |
| Client | `bot/client.py` | HMAC signing, HTTP session, retry, response/error handling |
| Validators | `bot/validators.py` | Type coercion, domain rules, cross-field checks |
| Logging | `bot/logging_config.py` | One-call setup for file + console handlers |

---

## Requirements

```
requests>=2.31.0
click>=8.1.7
python-dotenv>=1.0.0
urllib3>=2.0.0
```

Python 3.8+ required.