# Polymarket Insider Monitor Bot

Monitor Polymarket for potential "insider" bets and get Discord alerts.

## Features

- 🎯 **Smart Filtering**: BUY trades only, bet > $950, price < $0.70, user bets ≤ 20
- 🐋 **Tiered Alerts**: Whale ($10k+) and High-Confidence (price < $0.20) channels
- ⚡ **Server-side Filtering**: Efficient API calls using Polymarket's filter parameters
- 🔄 **Real-time Polling**: 5-second intervals with duplicate detection

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env with your Discord webhook URL(s)

# Run
python -m src.main
```

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `DISCORD_WEBHOOK_URL` | required | Default Discord webhook |
| `DISCORD_WEBHOOK_HIGH_CONFIDENCE` | optional | Webhook for price < $0.20 |
| `DISCORD_WEBHOOK_WHALE` | optional | Webhook for bet > $9,999 |
| `MIN_BET_USD` | 950 | Minimum bet threshold |
| `MAX_USER_BETS` | 20 | Maximum user lifetime bets |
| `MAX_PRICE` | 0.70 | Maximum price per share |
| `HIGH_CONFIDENCE_PRICE` | 0.20 | Price threshold for high-confidence tier |
| `WHALE_BET_THRESHOLD` | 9999 | Bet threshold for whale tier |

## Alert Tiers

| Tier | Condition | Webhook |
|------|-----------|---------|
| 🐋 Whale | Bet > $9,999 | `DISCORD_WEBHOOK_WHALE` + default |
| 🎯 High Confidence | Price < $0.20 | `DISCORD_WEBHOOK_HIGH_CONFIDENCE` + default |
| 📊 Standard | All other qualifying | `DISCORD_WEBHOOK_URL` only |

## Project Structure

```
polymarket_monitor/
├── src/
│   ├── api/           # Polymarket API clients
│   ├── services/      # Monitor, filter, Discord notifier
│   ├── models.py      # Data models
│   ├── config.py      # Configuration
│   └── main.py        # Entry point
├── .env.example       # Example configuration
├── requirements.txt   # Dependencies
└── README.md
```

## License

MIT
