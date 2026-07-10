"""Scheduler for running daily collection at specified time.

This scheduler is designed to be run by Windows Task Scheduler.
It checks if today is a trading day, and if so, collects data and sends reports.

Usage:
    python scheduler.py              # Run daily job (checks trading day, exits after completion)
    python scheduler.py --once       # Run once immediately (for testing/catch-up)
    python scheduler.py --check      # Check if today is trading day and exit
    python scheduler.py --daily      # Alias for default behavior (Windows scheduled task)

This scheduler only runs on trading days (Monday-Friday, excluding holidays).
"""

import argparse
import base64
import csv
import logging
import logging.handlers
import os
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from quant_panel.collector import DataCollector
from quant_panel.config import Config
from quant_panel.db import Database
from quant_panel.email_sender import EmailSender
from quant_panel.report import ReportData, ReportGenerator
from quant_panel.transaction import calculate_trading_costs

# Project root directory
PROJECT_ROOT = Path(__file__).parent


def setup_logging(log_dir: str = None, level: str = "INFO",
                  max_bytes: int = 10 * 1024 * 1024, backup_count: int = 30) -> logging.Logger:
    """Setup rotating file logging.

    Args:
        log_dir: Directory to store log files. Defaults to PROJECT_ROOT/logs
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        max_bytes: Maximum size of each log file in bytes (default 10MB)
        backup_count: Number of backup log files to keep (default 30)

    Returns:
        Configured logger instance
    """
    if log_dir is None:
        log_dir = str(PROJECT_ROOT / "logs")

    # Create log directory
    os.makedirs(log_dir, exist_ok=True)

    # Log file path with date
    log_file = Path(log_dir) / f"scheduler_{date.today()}.log"

    # Create logger
    logger = logging.getLogger("quant_panel.scheduler")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Clear existing handlers
    logger.handlers.clear()

    # Rotating file handler
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8"
    )
    file_handler.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Console handler (for debugging when running manually)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)

    # Formatter
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    # Add handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


# Initialize logger
logger = setup_logging()

# Path to trading calendar CSV - relative to project root
# scheduler.py is in F:\Project\quant-panel\scheduler.py
# data folder is at F:\Project\quant-panel\data\


def load_trading_calendar(year: int = None) -> set:
    """Load holiday dates from CSV file.

    Args:
        year: Year to load calendar for. Defaults to current year.

    Returns:
        Set of date objects representing holidays
    """
    if year is None:
        year = datetime.now().year

    holidays = set()
    calendar_file = PROJECT_ROOT / "data" / f"trading_calendar_{year}.csv"

    if not calendar_file.exists():
        logger.warning(f"Trading calendar not found: {calendar_file}")
        return holidays

    try:
        with open(calendar_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get('is_holiday') == '1':
                    holidays.add(date.fromisoformat(row['date']))
        logger.info(f"Loaded {len(holidays)} holidays from {calendar_file}")
    except Exception as e:
        logger.error(f"Failed to load trading calendar: {e}")

    return holidays


def is_trading_day(check_date: date = None) -> bool:
    """Check if given date is a trading day.

    A trading day is:
    - Monday through Friday
    - Not a holiday (from CSV calendar)

    Args:
        check_date: Date to check. Defaults to today.

    Returns:
        True if trading day, False otherwise
    """
    if check_date is None:
        check_date = date.today()

    # Check weekend
    if check_date.weekday() >= 5:  # Saturday=5, Sunday=6
        return False

    # Check holidays from CSV
    holidays = load_trading_calendar(check_date.year)
    if check_date in holidays:
        return False

    return True


def check_calendar_available(check_date: date = None) -> bool:
    """Check if trading calendar is available for the given date.

    Args:
        check_date: Date to check. Defaults to today.

    Returns:
        True if calendar file exists, False otherwise
    """
    if check_date is None:
        check_date = date.today()

    calendar_file = PROJECT_ROOT / "data" / f"trading_calendar_{check_date.year}.csv"
    return calendar_file.exists()


def check_miniqmt_online(client_path: str) -> bool:
    """Check if MiniQMT is online and accessible.

    Args:
        client_path: Path to MiniQMT client directory

    Returns:
        True if MiniQMT is online, False otherwise
    """
    path = Path(client_path)
    if not path.exists():
        return False

    # Check if path is accessible (MiniQMT should be running)
    try:
        # Try to list directory - if MiniQMT is running, this should succeed
        list(path.iterdir())
        return True
    except PermissionError:
        # Directory exists but not accessible
        return False
    except Exception:
        return False


def load_config() -> Config:
    """Load configuration."""
    try:
        return Config.from_yaml("config.yaml")
    except FileNotFoundError:
        logger.info("config.yaml not found, loading from xtquant config")
        return Config.from_xtquant_config()


def collect_and_report(account_id: str, config: Config, db: Database, calendar_warning: bool = False):
    """Collect data and send report for one account.

    Args:
        account_id: Account ID to process
        config: Configuration object
        db: Database object
        calendar_warning: If True, add warning to email about missing calendar

    Returns:
        True if successful, False otherwise
    """
    account_config = config.get_account(account_id)
    if not account_config:
        logger.error(f"Account not found: {account_id}")
        return False

    logger.info(f"Processing account: {account_id}")

    try:
        # Collect data
        with DataCollector(account_config.client_path, account_id) as collector:
            asset, positions = collector.collect_daily_data(date.today())
            trades = collector.query_trades()

            if asset:
                db.save_daily_summary(
                    record_date=date.today(),
                    account_id=account_id,
                    total_asset=asset.total_asset,
                    cash=asset.cash,
                    market_value=asset.market_value,
                )
                logger.info(f"Asset saved: {asset.total_asset:,.2f}")

            for pos in positions:
                db.save_position_snapshot(
                    record_date=date.today(),
                    account_id=account_id,
                    stock_code=pos.stock_code,
                    stock_name=pos.stock_name,
                    volume=pos.volume,
                    market_value=pos.market_value,
                    cost_price=pos.cost_price,
                    current_price=pos.current_price,
                )
            logger.info(f"Positions saved: {len(positions)} stocks")

            # Save trade records with trading costs
            for trade in (trades or []):
                costs = calculate_trading_costs(
                    amount=trade.get("amount", 0),
                    direction=trade.get("direction", "buy"),
                )
                db.save_trade_record(
                    record_date=date.today(),
                    account_id=account_id,
                    stock_code=trade["stock_code"],
                    stock_name=trade.get("stock_name", ""),
                    traded_time=trade.get("traded_time", ""),
                    direction=0 if trade.get("direction") == "buy" else 1,
                    volume=trade.get("volume", 0),
                    price=trade.get("price", 0),
                    amount=trade.get("amount", 0),
                    commission=costs.commission,
                    stamp_duty=costs.stamp_duty,
                    transfer_fee=costs.transfer_fee,
                    total_cost=costs.total_cost,
                )
            if trades:
                logger.info(f"Trades saved: {len(trades)} records")

        # Generate and send report if email configured and asset data available
        if config.email.username and config.email.password:
            if not asset:
                logger.error(f"Cannot generate report: asset data is None for {account_id}")
                return False

            # Get previous day for comparison
            all_data = db.get_daily_summary(account_id)
            previous = None
            if len(all_data) >= 2:
                # Get second to last (today's was just added)
                previous = all_data[-2] if all_data[-1].date == date.today() else all_data[-1]

            saved_positions = db.get_position_snapshots(account_id, date.today())

            # Get trading costs
            daily_trading_costs = db.get_daily_trading_costs(account_id, date.today())
            cumulative_trading_costs = db.get_cumulative_trading_costs(account_id)

            report_data = ReportData(
                account_id=account_id,
                report_date=date.today(),
                current_asset=asset if asset else None,
                previous_asset=previous,
                positions=saved_positions,
                trades=trades,
                daily_trading_costs=daily_trading_costs,
                cumulative_trading_costs=cumulative_trading_costs,
            )

            generator = ReportGenerator()
            html = generator.generate_report(report_data)

            # Add calendar warning to HTML if needed
            if calendar_warning:
                warning_html = "<div style='background:#fff3cd;padding:10px;margin:10px;border:1px solid #ffc107;border-radius:4px;'>⚠️ <b>提示:</b> 今日交易日历数据缺失，请确认是否为交易日。</div>"
                html = html.replace("<body>", f"<body>{warning_html}")

            sender = EmailSender(
                smtp_host=config.email.smtp_host,
                smtp_port=config.email.smtp_port,
                username=config.email.username,
                password=config.email.password,
            )

            daily_change = 0.0
            if previous and asset:
                daily_change = asset.total_asset - previous.total_asset

            subject = f"[资产日报] {account_id} | {date.today()} | {'+' if daily_change >= 0 else ''}{daily_change:,.0f}"
            if calendar_warning:
                subject = f"[日历缺失] {subject}"

            success = sender.send_report(
                to_address=config.email.to,
                subject=subject,
                html_content=html,
            )

            if success:
                logger.info(f"Report sent for {account_id}")
            else:
                logger.error(f"Failed to send report for {account_id}")

        # ── Feishu bot report (non-fatal — failure does not block the job) ──
        if config.feishu and asset:
            try:
                from quant_panel.feishu_sender import FeishuSender

                # Build ReportData from the already-collected data
                all_data = db.get_daily_summary(account_id)
                previous = None
                if len(all_data) >= 2:
                    previous = all_data[-2] if all_data[-1].date == date.today() else all_data[-1]

                saved_positions = db.get_position_snapshots(account_id, date.today())
                daily_trading_costs = db.get_daily_trading_costs(account_id, date.today())
                cumulative_trading_costs = db.get_cumulative_trading_costs(account_id)

                feishu_report_data = ReportData(
                    account_id=account_id,
                    report_date=date.today(),
                    current_asset=asset,
                    previous_asset=previous,
                    positions=saved_positions,
                    trades=trades,
                    daily_trading_costs=daily_trading_costs,
                    cumulative_trading_costs=cumulative_trading_costs,
                )

                # Generate chart PNG (reuse existing chart generator)
                chart_png = None
                if config.feishu.chart_enabled:
                    chart_history = db.get_daily_summary(
                        account_id,
                        end_date=date.today(),
                        start_date=date.today() - timedelta(days=config.feishu.chart_days),
                    )
                    if len(chart_history) >= 2:
                        generator = ReportGenerator()
                        img_b64 = generator.generate_asset_chart(chart_history)
                        if img_b64:
                            chart_png = base64.b64decode(img_b64)

                feishu_sender = FeishuSender(config.feishu)
                feishu_ok = feishu_sender.send_report(feishu_report_data, chart_png)
                if feishu_ok:
                    logger.info(f"Feishu report sent for {account_id}")
                else:
                    logger.warning(f"Feishu report failed for {account_id} (email was sent)")
            except Exception as feishu_err:
                logger.error(f"Feishu send failed for {account_id}: {feishu_err}")
                # Non-fatal: email already went out, don't fail the whole job

        return True

    except Exception as e:
        logger.exception(f"Failed to process {account_id}: {e}")
        return False


def daily_job():
    """Daily job to collect data and send reports.

    Returns:
        True if at least one account was processed successfully, False otherwise
    """
    today = date.today()

    logger.info("-" * 50)
    logger.info("Starting daily collection job")
    logger.info(f"Time: {datetime.now()}")
    logger.info(f"Date: {today}")
    logger.info(f"Is trading day: Yes")

    config = load_config()
    db = Database(config.storage.db_path)

    # Check MiniQMT availability before processing
    miniqmt_online = False
    for account in config.accounts:
        account_config = config.get_account(account.id)
        if account_config and check_miniqmt_online(account_config.client_path):
            miniqmt_online = True
            break

    if not miniqmt_online:
        logger.error("MiniQMT does not appear to be online. Skipping collection.")
        return False

    success_count = 0
    error_count = 0
    for account in config.accounts:
        logger.info(f"Processing account: {account.id}")
        if collect_and_report(account.id, config, db):
            success_count += 1
        else:
            error_count += 1

    logger.info(f"Completed: {success_count}/{len(config.accounts)} accounts successful")
    if error_count > 0:
        logger.error(f"Failed: {error_count}/{len(config.accounts)} accounts")
    logger.info("-" * 50)

    return success_count > 0


def run_daily():
    """Run daily job immediately and exit.

    This is the main entry point for Windows Task Scheduler.
    It checks if today is a trading day, and if so, collects data and sends reports.
    """
    today = date.today()

    logger.info("=" * 60)
    logger.info("QUANT-PANEL DAILY JOB STARTED")
    logger.info("=" * 60)
    logger.info(f"Start time: {datetime.now()}")
    logger.info(f"Today's date: {today}")
    logger.info(f"Day of week: {today.strftime('%A')}")

    # Check if trading day
    is_trading = is_trading_day(today)
    calendar_exists = check_calendar_available(today)

    logger.info(f"Is trading day: {is_trading}")
    logger.info(f"Trading calendar exists: {calendar_exists}")

    if not is_trading:
        logger.info("NOT a trading day (weekend or holiday). Exiting.")
        logger.info("=" * 60)
        print(f"\n今日不是交易日，已跳过数据收集。")
        print(f"日期：{today} ({today.strftime('%A')})")
        return 0

    if not calendar_exists:
        logger.warning(f"Trading calendar not found for year {today.year}")
        logger.warning("Proceeding with caution - please ensure today is a trading day")

    # Run the daily collection job
    job_success = daily_job()

    logger.info("=" * 60)
    logger.info("QUANT-PANEL DAILY JOB COMPLETED")
    logger.info(f"End time: {datetime.now()}")
    logger.info("=" * 60)

    return 0 if job_success else 1


def run_scheduler():
    """Run the scheduler loop (deprecated - kept for backwards compatibility).

    Note: This function is deprecated. Use run_daily() instead for Windows Task Scheduler.
    """
    raise RuntimeError(
        "Continuous scheduler mode is no longer supported. "
        "Please use Windows Task Scheduler with run_daily_task.bat or run 'python scheduler.py --daily'"
    )


def run_once():
    """Run collection immediately (for testing or catch-up)."""
    logger.info("=" * 50)
    logger.info("Running one-time collection")
    logger.info(f"Time: {datetime.now()}")

    today = date.today()

    # Check if trading day
    if not is_trading_day(today):
        logger.warning(f"Today ({today}) is not a trading day, but proceeding with --once flag")

    # Check calendar
    calendar_warning = not check_calendar_available(today)
    if calendar_warning:
        logger.warning(f"Trading calendar not found for {today}")

    config = load_config()
    db = Database(config.storage.db_path)

    success_count = 0
    for account in config.accounts:
        if collect_and_report(account.id, config, db, calendar_warning):
            success_count += 1

    logger.info("=" * 50)
    logger.info(f"One-time collection completed: {success_count}/{len(config.accounts)} accounts")
    logger.info("=" * 50)

    return 0 if success_count > 0 else 1


def check_status():
    """Check if today is a trading day and exit."""
    today = date.today()
    is_trading = is_trading_day(today)
    calendar_exists = check_calendar_available(today)

    print(f"\n{'='*50}")
    print(f"Date: {today}")
    print(f"Day of week: {today.strftime('%A')}")
    print(f"Is trading day: {'Yes' if is_trading else 'No'}")
    print(f"Trading calendar exists: {'Yes' if calendar_exists else 'No'}")

    if not calendar_exists:
        print(f"\n⚠️  WARNING: Trading calendar not found for year {today.year}")
        print(f"   Please add: data/trading_calendar_{today.year}.csv")

    print(f"{'='*50}\n")

    return 0 if is_trading else 1


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Quant Panel Scheduler")
    parser.add_argument("--once", action="store_true", help="Run collection once immediately")
    parser.add_argument("--check", action="store_true", help="Check trading day status and exit")
    parser.add_argument("--daily", action="store_true", help="Run daily job (default, for Windows Task Scheduler)")
    args = parser.parse_args()

    try:
        if args.once:
            sys.exit(run_once())
        elif args.check:
            sys.exit(check_status())
        elif args.daily:
            sys.exit(run_daily())
        else:
            # Default behavior: run daily job (for Windows Task Scheduler)
            sys.exit(run_daily())
    except KeyboardInterrupt:
        logger.info("\nScheduler stopped by user")
        sys.exit(0)
    except Exception as e:
        logger.exception(f"Scheduler error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
