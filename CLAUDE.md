# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**quant-panel** is a personal quantitative trading asset monitoring system that automatically collects account data from Guojin Securities MiniQMT client and generates daily reports.

### Core Features
- Daily 15:05 automatic collection of configured accounts
- Asset trend charts and position analysis
- HTML report generation with email delivery
- Feishu (飞书) bot reporting via interactive cards
- SQLite storage for historical data

## Commands

```bash
# Environment setup
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
pip install -r requirements-dev.txt

# Run all tests
pytest

# Run specific test module
pytest tests/test_collector.py -v

# Run with coverage
pytest --cov=quant_panel

# CLI commands
python cli.py collect              # Collect daily data for all accounts
python cli.py collect --account YOUR_ACCOUNT_ID
python cli.py current              # Query real-time assets
python cli.py report               # Generate HTML report
python cli.py send-report          # Generate and send email report
python cli.py send-feishu          # Generate and send Feishu bot report
python cli.py send-feishu --account YOUR_ACCOUNT_ID
python cli.py history --account YOUR_ACCOUNT_ID --days 30

# Start scheduler (Windows Task Scheduler)
# Install task (run as Administrator):
#   Right-click install_task.bat → Run as administrator
# Or run manually:
python scheduler.py --daily          # Run daily job (checks trading day)
python scheduler.py --check          # Check if today is trading day
python scheduler.py --once           # Run once immediately (testing)
```

## Windows Task Scheduler

The scheduler is designed to run via Windows Task Scheduler, not as a continuous daemon.

### Installation

1. Run `install_task.bat` as Administrator
2. This creates a task named `QuantPanel-Daily` that runs weekdays at 15:10

### Scripts

| File | Purpose |
|------|---------|
| `run_daily_task.vbs` | Runs silently (no visible window) |
| `run_daily_task.bat` | Activates venv and runs scheduler |
| `install_task.bat` | Creates Windows Task Scheduler task |

### Logs

Logs are stored in `logs/` directory with automatic rotation:
- Format: `scheduler_YYYY-MM-DD.log`
- Max size: 10MB per file
- Retention: 30 backup files

See `WINDOWS_TASK_README.md` for detailed documentation.

## Architecture

### Flat Layout Structure
```
quant-panel/
├── venv/                      # Virtual environment
├── data/
│   ├── quant_panel.db         # SQLite database
│   └── trading_calendar_*.csv # Trading calendars
├── logs/                      # Log files (auto-created)
│   └── scheduler_YYYY-MM-DD.log
├── quant_panel/               # Main package
│   ├── config.py              # YAML config loading
│   ├── db.py                  # SQLite operations
│   ├── collector.py           # MiniQMT data queries
│   ├── report.py              # HTML report generation
│   ├── email_sender.py        # SMTP email sending
│   ├── feishu_sender.py       # Feishu bot card sending
│   └── transaction.py         # Trading cost calculations
├── tests/                     # Test modules
├── cli.py                     # CLI entry point
├── scheduler.py               # Daily job runner (Windows Task Scheduler)
├── run_daily_task.bat         # Batch script for scheduled task
├── run_daily_task.vbs         # VBScript to run silently
├── install_task.bat           # Install Windows Task Scheduler task
├── logging_config.yaml        # Logging configuration
├── config.yaml                # User configuration (git-ignored)
└── WINDOWS_TASK_README.md     # Detailed Windows task documentation
```

### Data Flow
```
scheduler.py (15:05)
    ↓
collector.py → xtquant queries (read-only)
    ↓
db.py → SQLite save
    ↓
report.py → HTML + matplotlib charts
    ↓
email_sender.py → SMTP send
    ↓
feishu_sender.py → Feishu OpenAPI card send
```

### Key Components

**DataCollector** (`collector.py`): Read-only wrapper around `xtquant`. Uses `ReadOnlyCallback` and `__getattr__` to block all trading methods (`order_stock`, `cancel_order_stock`, etc.).

**Database** (`db.py`): SQLite manager with two tables:
- `daily_summary`: date, account_id, total_asset, cash, market_value
- `position_snapshot`: date, account_id, stock_code, stock_name, volume, market_value

**Config** (`config.py`): Loads from `config.yaml` or xtquant's `config.json`. Supports AccountConfig, EmailConfig, StorageConfig, ScheduleConfig, FeishuConfig.

**FeishuSender** (`feishu_sender.py`): Sends daily asset reports via Feishu self-built app bot (OpenAPI). Converts ReportData into interactive cards (Schema 2.0) with markdown tables, embedded chart images, and auto-generated commentary. Zero extra dependencies — uses stdlib `urllib` for the three REST endpoints (token, image upload, message send).

## Feishu Bot Setup

The Feishu bot uses a self-built app (自建应用) via OpenAPI. It sends interactive card messages with asset overview, trend chart, positions/trades tables, and commentary.

### Prerequisites

1. Go to [Feishu Open Platform](https://open.feishu.cn) and create a self-built app
2. Get `app_id` and `app_secret` from the app's "Credentials" page
3. Enable bot capability and grant permissions: `im:message:send_as_bot`, `im:resource`
4. Publish the app (or keep in developer mode for testing)
5. Find your `open_id` in the Feishu client under the bot's profile

### Configuration

Add to `config.yaml`:

```yaml
feishu:
  app_id: "cli_xxxxxxxxxxxx"
  app_secret: "xxxxxxxxxxxxxxxx"
  receive_id_type: "open_id"    # open_id | user_id | email | chat_id
  receive_ids:
    - "ou_xxxxxxxxxxxx"         # Your Feishu open_id
  chart_enabled: true           # Embed asset trend chart
  chart_days: 60               # Days of history for the chart
```

### Card Format

The Feishu card message contains:
- **Header**: "📊 资产日报 - {short_id}" with green/red/blue template
- **Overview**: Total asset, daily change (color-coded), market value, cash
- **Chart**: Asset trend line chart (matplotlib → PNG upload → embedded image)
- **Positions**: Top 10 holdings as markdown table with profit/loss coloring
- **Trades**: Today's trades as markdown table with direction coloring
- **Costs**: Daily + cumulative trading cost breakdown
- **Commentary**: Auto-generated Chinese market commentary
- **Footer**: Auto-generation disclaimer

### Testing

```bash
# Send Feishu report for all accounts
python cli.py send-feishu

# Send for a single account
python cli.py send-feishu --account YOUR_ACCOUNT_ID

# Run full daily job (collect + email + feishu)
python scheduler.py --once
```

## Security Rules (xtquant)

**FORBIDDEN** - Never implement or call:
- `order_stock()`, `order_stock_async()`
- `cancel_order_stock()`, `cancel_order_stock_async()`
- `fund_transfer()`

**ALLOWED** - Query operations only:
- `query_stock_asset()`, `query_stock_positions()`, `query_stock_trades()`

## Security

### Sensitive Information
This repository has been sanitized of all sensitive information. When contributing:

- **NEVER commit** `config.yaml` - it contains real account IDs and email credentials
- **NEVER commit** database files (`*.db`, `*.sqlite`) - they contain real account data
- **NEVER commit** log files - they may contain account information
- Use placeholder values (`YOUR_ACCOUNT_ID`, `your_email@example.com`) in examples

### .gitignore Protected Files
The following files are git-ignored and should never be committed:
- `config.yaml` - user configuration with credentials
- `*.db`, `*.sqlite` - database files
- `logs/*.log` - log files
- `data/*.db` - SQLite databases
- `reports/*.html` - generated reports

## Development Conventions

### Git Commits
```
<type>: <subject>

<body>

Co-authored-by: Claude <claude@anthropic.com>
```

Types: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`

### Testing
- One test file per module: `test_<module>.py`
- Use pytest fixtures and mocking for MiniQMT-dependent tests
- All tests must pass before committing: `pytest`

### Code Style
- All functions must have type annotations
- All public functions must have docstrings (Google style)
