#!/usr/bin/env python3
"""Diagnose MiniQMT connection issues.

Usage:
    python diagnose.py
"""

import sys
import time
from pathlib import Path


def test_connection():
    """Test MiniQMT connection step by step."""
    print("=" * 60)
    print("MiniQMT 连接诊断")
    print("=" * 60)

    # Load config
    try:
        from quant_panel.config import Config
        config = Config.from_yaml("config.yaml")
        account = config.accounts[0]
        print(f"✓ 配置加载成功")
        print(f"  账户: {account.id}")
        print(f"  路径: {account.client_path}")
    except Exception as e:
        print(f"✗ 配置加载失败: {e}")
        return 1

    # Check path
    path = Path(account.client_path)
    if not path.exists():
        print(f"✗ 路径不存在: {account.client_path}")
        return 1
    print(f"✓ 路径存在")

    # Import xtquant
    try:
        from xtquant.xttrader import XtQuantTrader, XtQuantTraderCallback
        from xtquant.xttype import StockAccount
        print(f"✓ xtquant 导入成功")
    except Exception as e:
        print(f"✗ xtquant 导入失败: {e}")
        return 1

    # Try connection step by step
    print("\n" + "-" * 60)
    print("开始连接测试...")
    print("-" * 60)

    session_id = int(time.time())
    print(f"1. 创建 XtQuantTrader (session_id={session_id})")
    try:
        trader = XtQuantTrader(account.client_path, session_id)
        print("   ✓ 创建成功")
    except Exception as e:
        print(f"   ✗ 创建失败: {e}")
        return 1

    print(f"2. 注册回调")
    try:
        class TestCallback(XtQuantTraderCallback):
            pass
        callback = TestCallback()
        trader.register_callback(callback)
        print("   ✓ 注册成功")
    except Exception as e:
        print(f"   ✗ 注册失败: {e}")
        return 1

    print(f"3. 启动 trader")
    try:
        trader.start()
        time.sleep(0.5)
        print("   ✓ 启动成功")
    except Exception as e:
        print(f"   ✗ 启动失败: {e}")
        return 1

    print(f"4. 连接 MiniQMT")
    try:
        result = trader.connect()
        print(f"   返回代码: {result}")
        if result == 0:
            print("   ✓ 连接成功")
        else:
            print(f"   ✗ 连接失败 (代码 {result})")
            return 1
    except Exception as e:
        print(f"   ✗ 连接异常: {e}")
        return 1

    time.sleep(0.5)

    print(f"5. 创建 StockAccount")
    try:
        acc = StockAccount(account.id)
        print(f"   ✓ 创建成功: {acc}")
    except Exception as e:
        print(f"   ✗ 创建失败: {e}")
        return 1

    print(f"6. 订阅账户")
    try:
        result = trader.subscribe(acc)
        print(f"   返回代码: {result}")
        if result == 0:
            print("   ✓ 订阅成功")
        else:
            print(f"   ✗ 订阅失败 (代码 {result})")
            print("\n   可能原因:")
            print("   1. 账户未在 MiniQMT 中登录")
            print("   2. 账户ID错误")
            print("   3. MiniQMT 处于离线状态")
            return 1
    except Exception as e:
        print(f"   ✗ 订阅异常: {e}")
        return 1

    print(f"7. 测试查询资产")
    try:
        asset = trader.query_stock_asset(acc)
        if asset:
            print(f"   ✓ 查询成功")
            print(f"     总资产: ¥{asset.total_asset:,.2f}")
            print(f"     持仓市值: ¥{asset.market_value:,.2f}")
            print(f"     可用资金: ¥{asset.cash:,.2f}")
        else:
            print(f"   ✗ 查询返回空")
    except Exception as e:
        print(f"   ✗ 查询异常: {e}")

    # Cleanup
    try:
        trader.stop()
        print("\n✓ 连接测试完成，已断开")
    except:
        pass

    return 0


if __name__ == "__main__":
    sys.exit(test_connection())
