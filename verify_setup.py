#!/usr/bin/env python3
"""Setup verification script for quant-panel.

This script verifies that the configuration is correct and all
components are working properly.

Usage:
    python verify_setup.py
"""

import sys
from pathlib import Path


def check_color():
    """Check if terminal supports colors."""
    return sys.platform != "win32" or "ANSICON" in os.environ


def print_status(message: str, status: str, details: str = ""):
    """Print status message with color."""
    if status == "OK":
        symbol = "✅"
        color = "\033[92m"  # Green
    elif status == "FAIL":
        symbol = "❌"
        color = "\033[91m"  # Red
    elif status == "WARN":
        symbol = "⚠️"
        color = "\033[93m"  # Yellow
    else:
        symbol = "ℹ️"
        color = "\033[94m"  # Blue

    reset = "\033[0m"

    if check_color():
        print(f"{symbol} {color}{message}{reset}")
    else:
        print(f"{symbol} {message}")

    if details:
        print(f"   {details}")


def verify_config():
    """Verify configuration file."""
    print("\n" + "="*50)
    print("检查配置")
    print("="*50)

    config_path = Path("config.yaml")

    if not config_path.exists():
        print_status(
            "配置文件不存在",
            "FAIL",
            "请复制 config.example.yaml 为 config.yaml 并填写配置"
        )
        return False

    try:
        from quant_panel.config import Config
        config = Config.from_yaml("config.yaml")

        print_status("配置文件格式正确", "OK")

        # Check accounts
        if not config.accounts:
            print_status("没有配置账户", "FAIL")
            return False

        print_status(f"配置了 {len(config.accounts)} 个账户", "OK")
        for acc in config.accounts:
            print(f"   - 账户: {acc.id}")
            print(f"     路径: {acc.client_path}")

            # Check if path exists
            client_path = Path(acc.client_path)
            if not client_path.exists():
                print_status(f"账户 {acc.id} 的 MiniQMT 路径不存在", "WARN")
            else:
                print_status(f"账户 {acc.id} 路径有效", "OK")

        # Check email config
        if config.email.username and config.email.password:
            print_status("邮件配置完整", "OK")
            print(f"   发件人: {config.email.username}")
            print(f"   收件人: {config.email.to}")
            print(f"   SMTP: {config.email.smtp_host}:{config.email.smtp_port}")
        else:
            print_status(
                "邮件配置不完整",
                "WARN",
                "可以手动采集数据，但无法发送邮件报告"
            )

        return True

    except Exception as e:
        print_status("配置文件解析失败", "FAIL", str(e))
        return False


def verify_database():
    """Verify database can be created."""
    print("\n" + "="*50)
    print("检查数据库")
    print("="*50)

    try:
        from quant_panel.config import Config
        from quant_panel.db import Database

        try:
            config = Config.from_yaml("config.yaml")
        except:
            config = Config.from_xtquant_config()

        db = Database(config.storage.db_path)

        print_status("数据库连接成功", "OK")
        print(f"   路径: {config.storage.db_path}")

        # Check if we can query
        for acc in config.accounts:
            dates = db.get_available_dates(acc.id)
            if dates:
                print_status(f"账户 {acc.id} 有 {len(dates)} 天历史数据", "OK")
            else:
                print_status(f"账户 {acc.id} 暂无数据", "WARN", "运行 'python cli.py collect' 采集")

        return True

    except Exception as e:
        print_status("数据库初始化失败", "FAIL", str(e))
        return False


def verify_xtquant():
    """Verify xtquant can be imported."""
    print("\n" + "="*50)
    print("检查 xtquant")
    print("="*50)

    try:
        import xtquant
        from xtquant.xttrader import XtQuantTrader
        from xtquant.xttype import StockAccount

        print_status("xtquant 已安装", "OK")
        return True

    except ImportError as e:
        print_status("xtquant 未安装", "FAIL", str(e))
        print("   请运行: pip install xtquant")
        return False


def verify_minqmt_connection():
    """Try to connect to MiniQMT."""
    print("\n" + "="*50)
    print("检查 MiniQMT 连接")
    print("="*50)

    try:
        from quant_panel.config import Config
        from quant_panel.collector import DataCollector

        try:
            config = Config.from_yaml("config.yaml")
        except:
            print_status("无配置文件，跳过连接测试", "WARN")
            return True

        if not config.accounts:
            print_status("无账户配置，跳过连接测试", "WARN")
            return True

        # Try first account
        acc = config.accounts[0]
        print(f"尝试连接账户: {acc.id}")
        print(f"路径: {acc.client_path}")

        try:
            with DataCollector(acc.client_path, acc.id) as collector:
                asset = collector.query_asset()

                if asset:
                    print_status("MiniQMT 连接成功", "OK")
                    print(f"   总资产: ¥{asset.total_asset:,.2f}")
                    print(f"   持仓市值: ¥{asset.market_value:,.2f}")
                    print(f"   可用资金: ¥{asset.cash:,.2f}")

                    positions = collector.query_positions()
                    print(f"   持仓数量: {len(positions)} 只股票")

                    return True
                else:
                    print_status("查询资产返回空", "FAIL")
                    print("   可能原因: MiniQMT 未登录或账户无数据")
                    return False

        except ConnectionError as e:
            print_status("连接 MiniQMT 失败", "FAIL", str(e))
            print("   可能原因: MiniQMT 未启动")
            print(f"   请检查路径: {acc.client_path}")
            return False

    except Exception as e:
        print_status("连接测试异常", "FAIL", str(e))
        return False


def verify_email():
    """Verify email configuration."""
    print("\n" + "="*50)
    print("检查邮件配置")
    print("="*50)

    try:
        from quant_panel.config import Config
        from quant_panel.email_sender import EmailSender

        try:
            config = Config.from_yaml("config.yaml")
        except:
            print_status("无配置文件，跳过邮件测试", "WARN")
            return True

        if not config.email.username or not config.email.password:
            print_status("邮件未配置", "WARN", "编辑 config.yaml 添加邮箱配置")
            return True

        print("测试 SMTP 连接...")
        sender = EmailSender(
            smtp_host=config.email.smtp_host,
            smtp_port=config.email.smtp_port,
            username=config.email.username,
            password=config.email.password,
        )

        # Just test connection, don't send
        if sender.test_connection():
            print_status("SMTP 连接成功", "OK")
            return True
        else:
            print_status("SMTP 连接失败", "FAIL")
            print("   可能原因: 邮箱/授权码错误，或 SMTP 未开启")
            return False

    except Exception as e:
        print_status("邮件测试异常", "FAIL", str(e))
        return False


def main():
    """Run all verification checks."""
    print("="*50)
    print("Quant Panel 安装验证")
    print("="*50)

    results = {
        "配置": verify_config(),
        "数据库": verify_database(),
        "xtquant": verify_xtquant(),
        "MiniQMT连接": verify_minqmt_connection(),
        "邮件": verify_email(),
    }

    # Summary
    print("\n" + "="*50)
    print("验证结果汇总")
    print("="*50)

    for name, passed in results.items():
        status = "通过" if passed else "失败"
        symbol = "✅" if passed else "❌"
        print(f"{symbol} {name}: {status}")

    all_passed = all(results.values())

    print("\n" + "="*50)
    if all_passed:
        print("✅ 所有检查通过！系统可以正常使用。")
        print("\n建议操作:")
        print("  1. 运行: python cli.py current")
        print("  2. 运行: python cli.py collect")
        print("  3. 启动定时任务: python scheduler.py")
    else:
        print("⚠️ 部分检查未通过，请根据提示修复问题。")
        print("\n常见问题:")
        print("  - MiniQMT未启动: 启动迅投极速交易终端")
        print("  - 配置错误: 检查 config.yaml 格式")
        print("  - 邮箱问题: 检查授权码是否正确")
    print("="*50)

    return 0 if all_passed else 1


if __name__ == "__main__":
    import os
    sys.exit(main())
