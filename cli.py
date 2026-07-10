"""Command line interface for quant-panel.

Usage:
    python cli.py collect [--account ACCOUNT_ID]
    python cli.py report [--account ACCOUNT_ID]
    python cli.py send-report [--account ACCOUNT_ID]
    python cli.py send-feishu [--account ACCOUNT_ID]
    python cli.py current [--account ACCOUNT_ID]
    python cli.py history --account ACCOUNT_ID [--days DAYS]
"""

import argparse
import base64
import logging
import sys
from datetime import date, timedelta
from typing import Optional

from quant_panel.collector import DataCollector
from quant_panel.config import Config
from quant_panel.db import Database
from quant_panel.email_sender import EmailSender
from quant_panel.report import ReportData, ReportGenerator
from quant_panel.transaction import calculate_trading_costs

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_config() -> Config:
    """Load configuration from file."""
    try:
        return Config.from_yaml("config.yaml")
    except FileNotFoundError:
        logger.info("config.yaml not found, loading from xtquant config")
        return Config.from_xtquant_config()


def _build_report_data(account_id: str, db: Database) -> Optional[ReportData]:
    """Assemble ReportData from the database for a given account.

    Shared by the email and Feishu send paths to avoid duplication.

    Args:
        account_id: Account identifier.
        db: Database instance.

    Returns:
        ReportData if data exists, ``None`` otherwise.
    """
    current = db.get_latest_summary(account_id)
    if not current:
        return None

    all_data = db.get_daily_summary(account_id)
    previous = all_data[-2] if len(all_data) >= 2 else None
    positions = db.get_position_snapshots(account_id, current.date)
    trades = db.get_trade_records(account_id, current.date)
    daily_costs = db.get_daily_trading_costs(account_id, current.date)
    cumulative_costs = db.get_cumulative_trading_costs(account_id)

    return ReportData(
        account_id=account_id,
        report_date=current.date,
        current_asset=current,
        previous_asset=previous,
        positions=positions,
        trades=trades,
        daily_trading_costs=daily_costs,
        cumulative_trading_costs=cumulative_costs,
    )


def cmd_collect(args):
    """Collect daily data."""
    from pathlib import Path

    config = load_config()
    db = Database(config.storage.db_path)

    accounts = [args.account] if args.account else [acc.id for acc in config.accounts]

    success_count = 0
    fail_count = 0

    for account_id in accounts:
        account_config = config.get_account(account_id)
        if not account_config:
            logger.error(f"❌ 账户未找到: {account_id}")
            continue

        # Check if MiniQMT path exists
        client_path = Path(account_config.client_path)
        if not client_path.exists():
            logger.error(f"❌ MiniQMT 路径不存在: {account_config.client_path}")
            logger.error("   请检查 config.yaml 中的 client_path 配置")
            fail_count += 1
            continue

        logger.info(f"📊 正在采集账户: {account_id}")

        try:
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
                    logger.info(f"✅ 资产已保存: ¥{asset.total_asset:,.2f}")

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
                    logger.info(f"✅ 持仓已保存: {len(positions)} 只股票")
                    success_count += 1

                    # Save trade records with trading costs
                    for trade in trades:
                        # Calculate trading costs
                        costs = calculate_trading_costs(
                            amount=trade.get("amount", 0),
                            direction=trade.get("direction", "buy"),
                        )
                        db.save_trade_record(
                            record_date=date.today(),
                            account_id=account_id,
                            stock_code=trade["stock_code"],
                            stock_name=trade.get("stock_name", ""),
                            order_id=trade.get("order_id"),
                            order_sysid=trade.get("order_sysid"),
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
                        logger.info(f"✅ 成交已保存：{len(trades)} 笔")
                else:
                    logger.error(f"❌ 未能获取资产数据（返回空）")
                    fail_count += 1

        except ConnectionError as e:
            logger.error(f"❌ 连接 MiniQMT 失败: {e}")
            logger.error("   可能原因:")
            logger.error("   1. MiniQMT 未启动 - 请启动迅投极速交易终端")
            logger.error("   2. 账户未登录 - 请在 MiniQMT 中登录账户")
            logger.error("   3. 路径错误 - 请检查 client_path 配置")
            fail_count += 1
        except Exception as e:
            logger.error(f"❌ 采集失败: {e}")
            fail_count += 1

    # Summary
    print(f"\n{'='*50}")
    print(f"采集完成: {success_count} 成功, {fail_count} 失败")
    print(f"{'='*50}")

    return 0 if success_count > 0 else 1


def cmd_report(args):
    """Generate and display report."""
    config = load_config()
    db = Database(config.storage.db_path)

    # Generate reports for all accounts or specific one
    if args.account:
        account_ids = [args.account]
    elif args.all:
        account_ids = [acc.id for acc in config.accounts]
    else:
        # Default: generate reports for all accounts
        account_ids = [acc.id for acc in config.accounts]

    success_count = 0
    for account_id in account_ids:
        # Get data
        current = db.get_latest_summary(account_id)
        if not current:
            logger.error(f"No data found for account: {account_id}")
            continue

        # Get previous day for comparison
        all_data = db.get_daily_summary(account_id)
        previous = None
        if len(all_data) >= 2:
            previous = all_data[-2]

        positions = db.get_position_snapshots(account_id, current.date)
        trades = db.get_trade_records(account_id, current.date)

        # Get trading costs
        daily_trading_costs = db.get_daily_trading_costs(account_id, current.date)
        cumulative_trading_costs = db.get_cumulative_trading_costs(account_id)

        # Generate report
        report_data = ReportData(
            account_id=account_id,
            report_date=current.date,
            current_asset=current,
            previous_asset=previous,
            positions=positions,
            trades=trades,
            daily_trading_costs=daily_trading_costs,
            cumulative_trading_costs=cumulative_trading_costs,
        )

        generator = ReportGenerator()
        html = generator.generate_report(report_data)

        # Save to file
        from pathlib import Path
        reports_dir = Path("reports")
        reports_dir.mkdir(exist_ok=True)
        output_file = reports_dir / f"report_{account_id}_{current.date}.html"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html)

        logger.info(f"Report saved to: {output_file}")
        success_count += 1

    print(f"\n{'='*50}")
    print(f"报告生成：{success_count}/{len(account_ids)} 成功")
    print(f"{'='*50}")
    return 0 if success_count > 0 else 1


def send_single_report(account_id: str, config: Config, db: Database) -> bool:
    """Send report for a single account via email."""
    report_data = _build_report_data(account_id, db)
    if not report_data:
        logger.error(f"No data found for account: {account_id}")
        return False

    generator = ReportGenerator()
    html = generator.generate_report(report_data)

    # Send email
    sender = EmailSender(
        smtp_host=config.email.smtp_host,
        smtp_port=config.email.smtp_port,
        username=config.email.username,
        password=config.email.password,
    )

    daily_change = 0.0
    if report_data.previous_asset:
        daily_change = report_data.current_asset.total_asset - report_data.previous_asset.total_asset

    subject = (
        f"[资产日报] {account_id} | {report_data.report_date} | "
        f"{'+' if daily_change >= 0 else ''}{daily_change:,.0f}"
    )

    success = sender.send_report(
        to_address=config.email.to,
        subject=subject,
        html_content=html,
    )

    if success:
        logger.info(f"Report sent for {account_id}")
    else:
        logger.error(f"Failed to send report for {account_id}")

    return success


def send_feishu_single_report(account_id: str, config: Config, db: Database) -> bool:
    """Send report for a single account via Feishu bot.

    Args:
        account_id: Account identifier.
        config: Application configuration (must have ``feishu`` set).
        db: Database instance.

    Returns:
        ``True`` if the Feishu card was sent successfully.
    """
    from quant_panel.feishu_sender import FeishuSender

    report_data = _build_report_data(account_id, db)
    if not report_data:
        logger.error(f"No data found for account: {account_id}")
        return False

    # Generate chart PNG (if enabled)
    chart_png: Optional[bytes] = None
    if config.feishu and config.feishu.chart_enabled:
        history = db.get_daily_summary(
            account_id,
            end_date=report_data.report_date,
            start_date=report_data.report_date - timedelta(days=config.feishu.chart_days),
        )
        if len(history) >= 2:
            generator = ReportGenerator()
            img_base64 = generator.generate_asset_chart(history)
            if img_base64:
                chart_png = base64.b64decode(img_base64)

    # Send via Feishu
    try:
        sender = FeishuSender(config.feishu)
        return sender.send_report(report_data, chart_png)
    except Exception as e:
        logger.error(f"Feishu send failed for {account_id}: {e}")
        return False


def cmd_send_report(args):
    """Generate and send report via email."""
    config = load_config()
    db = Database(config.storage.db_path)

    if not config.email.username or not config.email.password:
        logger.error("Email not configured")
        return 1

    # Determine which accounts to send
    if args.account:
        account_ids = [args.account]
    else:
        # Default: send all accounts
        account_ids = [acc.id for acc in config.accounts]
        logger.info(f"Sending reports for {len(account_ids)} accounts...")

    success_count = 0
    for account_id in account_ids:
        if send_single_report(account_id, config, db):
            success_count += 1

    print(f"\n{'='*50}")
    print(f"发送完成：{success_count}/{len(account_ids)} 成功")
    print(f"{'='*50}")

    return 0 if success_count > 0 else 1


def cmd_send_feishu(args):
    """Generate and send report via Feishu bot."""
    config = load_config()
    db = Database(config.storage.db_path)

    if not config.feishu:
        logger.error("Feishu is not configured in config.yaml (missing 'feishu:' section)")
        return 1

    # Determine which accounts to send
    if args.account:
        account_ids = [args.account]
    else:
        account_ids = [acc.id for acc in config.accounts]
        logger.info(f"Sending Feishu reports for {len(account_ids)} accounts...")

    success_count = 0
    for account_id in account_ids:
        if send_feishu_single_report(account_id, config, db):
            success_count += 1

    print(f"\n{'='*50}")
    print(f"飞书发送完成：{success_count}/{len(account_ids)} 成功")
    print(f"{'='*50}")

    return 0 if success_count > 0 else 1


def cmd_current(args):
    """Query current asset from MiniQMT."""
    from pathlib import Path

    config = load_config()

    account_id = args.account or config.accounts[0].id
    account_config = config.get_account(account_id)

    if not account_config:
        logger.error(f"❌ 账户未找到: {account_id}")
        return 1

    # Check if MiniQMT path exists
    client_path = Path(account_config.client_path)
    if not client_path.exists():
        logger.error(f"❌ MiniQMT 路径不存在: {account_config.client_path}")
        logger.error("   请检查 config.yaml 中的 client_path 配置")
        return 1

    try:
        with DataCollector(account_config.client_path, account_id) as collector:
            asset = collector.query_asset()
            positions = collector.query_positions()

            if asset:
                print(f"\n{'='*50}")
                print(f"账户: {account_id}")
                print(f"{'='*50}")
                print(f"总资产:     ¥{asset.total_asset:>15,.2f}")
                print(f"持仓市值:   ¥{asset.market_value:>15,.2f}")
                print(f"可用资金:   ¥{asset.cash:>15,.2f}")
                print(f"{'='*50}")
                print(f"持仓 ({len(positions)} 只股票):")
                for i, pos in enumerate(positions[:10], 1):
                    print(f"  {i}. {pos.stock_name} ({pos.stock_code}): {pos.volume:,}股, ¥{pos.market_value:,.2f}")
                if len(positions) > 10:
                    print(f"  ... 还有 {len(positions) - 10} 只")
            else:
                logger.error("❌ 查询资产返回空")
                return 1

    except ConnectionError as e:
        logger.error(f"❌ 连接 MiniQMT 失败")
        logger.error(f"   错误: {e}")
        logger.error("   可能原因:")
        logger.error("   1. MiniQMT 未启动 - 请启动迅投极速交易终端")
        logger.error("   2. 账户未登录 - 请在 MiniQMT 中登录账户")
        logger.error("   3. 路径错误 - 请检查 client_path 配置")
        return 1
    except Exception as e:
        logger.error(f"❌ 错误: {e}")
        return 1

    return 0


def cmd_history(args):
    """Show asset history."""
    config = load_config()
    db = Database(config.storage.db_path)

    account_id = args.account
    if not account_id:
        logger.error("--account is required")
        return 1

    days = args.days or 30
    end_date = date.today()
    start_date = end_date - timedelta(days=days)

    history = db.get_daily_summary(account_id, start_date, end_date)

    if not history:
        print(f"No data found for account {account_id}")
        return 0

    print(f"\n账户: {account_id} (最近 {len(history)} 天)")
    print(f"{'日期':<12} {'总资产':>15} {'日变动':>12} {'变动%':>8}")
    print("-" * 50)

    prev = None
    for h in history:
        change = ""
        change_pct = ""
        if prev:
            diff = h.total_asset - prev.total_asset
            pct = (diff / prev.total_asset * 100) if prev.total_asset > 0 else 0
            change = f"{diff:+,.0f}"
            change_pct = f"{pct:+.2f}%"
        print(f"{h.date:<12} ¥{h.total_asset:>13,.0f} {change:>12} {change_pct:>8}")
        prev = h

    return 0


def main():
    parser = argparse.ArgumentParser(description="Quant Panel - Asset monitoring tool")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # collect command
    collect_parser = subparsers.add_parser("collect", help="Collect daily data")
    collect_parser.add_argument("--account", help="Account ID to collect")

    # report command
    report_parser = subparsers.add_parser("report", help="Generate report")
    report_parser.add_argument("--account", help="Account ID")
    report_parser.add_argument("--all", action="store_true", help="Generate reports for all accounts (default)")

    # send-report command
    send_parser = subparsers.add_parser("send-report", help="Send report via email")
    send_parser.add_argument("--account", help="Account ID")
    send_parser.add_argument("--all", action="store_true", help="Send reports for all accounts")

    # send-feishu command
    feishu_parser = subparsers.add_parser("send-feishu", help="Send report via Feishu bot")
    feishu_parser.add_argument("--account", help="Account ID")
    feishu_parser.add_argument("--all", action="store_true", help="Send reports for all accounts")

    # current command
    current_parser = subparsers.add_parser("current", help="Query current asset")
    current_parser.add_argument("--account", help="Account ID")

    # history command
    history_parser = subparsers.add_parser("history", help="Show asset history")
    history_parser.add_argument("--account", required=True, help="Account ID")
    history_parser.add_argument("--days", type=int, default=30, help="Number of days")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    commands = {
        "collect": cmd_collect,
        "report": cmd_report,
        "send-report": cmd_send_report,
        "send-feishu": cmd_send_feishu,
        "current": cmd_current,
        "history": cmd_history,
    }

    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
