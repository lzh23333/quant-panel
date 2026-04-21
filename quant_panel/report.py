"""Report generation module.

Generates HTML reports with asset trend charts using matplotlib.
"""

import base64
import io
from dataclasses import dataclass
from datetime import date
from typing import List, Optional

import matplotlib
matplotlib.use('Agg')  # Use non-interactive backend
import matplotlib.pyplot as plt

from quant_panel.collector import PositionData
from quant_panel.db import DailySummary


@dataclass
class ReportData:
    """Data structure for daily report."""

    account_id: str
    report_date: date
    current_asset: DailySummary
    previous_asset: Optional[DailySummary]
    positions: List[PositionData]
    trades: List[dict]
    daily_trading_costs: dict = None  # Today's trading costs
    cumulative_trading_costs: dict = None  # Cumulative trading costs

    def __post_init__(self):
        if self.daily_trading_costs is None:
            self.daily_trading_costs = {"commission": 0.0, "stamp_duty": 0.0, "transfer_fee": 0.0, "total_cost": 0.0}
        if self.cumulative_trading_costs is None:
            self.cumulative_trading_costs = {"total_commission": 0.0, "total_stamp_duty": 0.0, "total_transfer_fee": 0.0, "total_cost": 0.0}


class ReportGenerator:
    """Generate HTML reports with charts."""

    def __init__(self):
        """Initialize report generator."""
        plt.style.use('seaborn-v0_8-whitegrid')

    def generate_report(self, data: ReportData) -> str:
        """Generate complete HTML report.

        Args:
            data: Report data including assets, positions, and trades

        Returns:
            HTML string
        """
        # Calculate changes
        daily_change = 0.0
        daily_change_pct = 0.0
        if data.previous_asset:
            daily_change = data.current_asset.total_asset - data.previous_asset.total_asset
            if data.previous_asset.total_asset > 0:
                daily_change_pct = (daily_change / data.previous_asset.total_asset) * 100

        # Generate asset trend chart
        chart_html = ""

        # Build HTML
        html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <meta name="format-detection" content="telephone=no">
    <title>资产日报 - {data.account_id} - {data.report_date}</title>
    <style>
        :root {{
            --bg-primary: #0a0a0f;
            --bg-secondary: #12121a;
            --bg-card: #1a1a25;
            --bg-hover: #252535;
            --text-primary: #ffffff;
            --text-secondary: #a0a0b0;
            --text-muted: #6a6a7a;
            --border-color: #2a2a3a;
            --accent-buy: #ff4757;
            --accent-sell: #2ed573;
            --accent-gold: #ffa502;
            --accent-blue: #3498db;
            --positive: #2ed573;
            --negative: #ff4757;
            --shadow-sm: 0 1px 3px rgba(0,0,0,0.3);
            --shadow-md: 0 4px 12px rgba(0,0,0,0.4);
            --shadow-lg: 0 8px 24px rgba(0,0,0,0.5);
            --radius-sm: 6px;
            --radius-md: 10px;
            --radius-lg: 14px;
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        html {{
            font-size: 16px;
            -webkit-text-size-adjust: 100%;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, "SF Pro SC", "SF Pro Text", "Helvetica Neue", Arial, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.5;
            min-height: 100vh;
            padding: 0;
        }}

        .wrapper {{
            max-width: 100%;
            overflow-x: hidden;
        }}

        /* Header */
        .header {{
            background: linear-gradient(135deg, var(--bg-secondary) 0%, var(--bg-card) 100%);
            border-bottom: 1px solid var(--border-color);
            padding: 16px 16px;
            position: sticky;
            top: 0;
            z-index: 100;
            backdrop-filter: blur(10px);
        }}

        .header-content {{
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .header-title {{
            display: flex;
            flex-direction: column;
            gap: 4px;
        }}

        .header-title h1 {{
            font-size: 1.1rem;
            font-weight: 700;
            color: var(--text-primary);
            letter-spacing: -0.02em;
        }}

        .header-meta {{
            font-size: 0.75rem;
            color: var(--text-muted);
        }}

        .account-badge {{
            background: var(--bg-hover);
            padding: 6px 12px;
            border-radius: var(--radius-sm);
            font-size: 0.7rem;
            font-weight: 600;
            color: var(--text-secondary);
            font-family: "SF Mono", "Monaco", "Consolas", monospace;
            border: 1px solid var(--border-color);
        }}

        /* Main Content */
        .content {{
            padding: 12px 12px;
        }}

        /* Section */
        .section {{
            margin-bottom: 16px;
        }}

        .section-header {{
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 12px;
            padding-bottom: 8px;
            border-bottom: 1px solid var(--border-color);
        }}

        .section-icon {{
            font-size: 1.1rem;
        }}

        .section-title {{
            font-size: 0.85rem;
            font-weight: 600;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}

        /* Summary Card */
        .summary-card {{
            background: var(--bg-card);
            border-radius: var(--radius-lg);
            padding: 16px;
            border: 1px solid var(--border-color);
            box-shadow: var(--shadow-md);
        }}

        .total-asset {{
            text-align: center;
            padding-bottom: 16px;
            margin-bottom: 16px;
            border-bottom: 1px solid var(--border-color);
        }}

        .total-asset-label {{
            font-size: 0.7rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.1em;
            margin-bottom: 6px;
        }}

        .total-asset-value {{
            font-size: 2rem;
            font-weight: 700;
            color: var(--text-primary);
            font-family: "SF Mono", "Monaco", "Consolas", monospace;
            letter-spacing: -0.03em;
        }}

        .total-asset-change {{
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 4px 10px;
            border-radius: 20px;
            font-size: 0.75rem;
            font-weight: 600;
            margin-top: 8px;
            font-family: "SF Mono", "Monaco", "Consolas", monospace;
        }}

        .change-positive {{
            background: rgba(46, 213, 115, 0.15);
            color: var(--positive);
        }}

        .change-negative {{
            background: rgba(255, 71, 87, 0.15);
            color: var(--negative);
        }}

        .summary-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }}

        .summary-item {{
            background: var(--bg-secondary);
            padding: 12px;
            border-radius: var(--radius-md);
        }}

        .summary-item-label {{
            font-size: 0.65rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.08em;
            margin-bottom: 4px;
        }}

        .summary-item-value {{
            font-size: 0.95rem;
            font-weight: 600;
            color: var(--text-primary);
            font-family: "SF Mono", "Monaco", "Consolas", monospace;
        }}

        .summary-item-sub {{
            font-size: 0.65rem;
            color: var(--text-muted);
            margin-top: 4px;
        }}

        /* Chart */
        .chart-container {{
            background: var(--bg-card);
            border-radius: var(--radius-lg);
            padding: 16px;
            border: 1px solid var(--border-color);
            box-shadow: var(--shadow-md);
            margin-bottom: 16px;
        }}

        .chart-container img {{
            width: 100%;
            height: auto;
            border-radius: var(--radius-md);
        }}

        /* Table */
        .table-wrapper {{
            background: var(--bg-card);
            border-radius: var(--radius-lg);
            border: 1px solid var(--border-color);
            overflow: hidden;
            box-shadow: var(--shadow-md);
        }}

        .table-scroll {{
            overflow-x: auto;
            -webkit-overflow-scrolling: touch;
            max-width: 100%;
        }}

        .table-scroll::-webkit-scrollbar {{
            height: 4px;
        }}

        .table-scroll::-webkit-scrollbar-track {{
            background: var(--bg-secondary);
        }}

        .table-scroll::-webkit-scrollbar-thumb {{
            background: var(--border-color);
            border-radius: 2px;
        }}

        table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.8rem;
            min-width: 500px;
        }}

        thead {{
            background: var(--bg-secondary);
        }}

        th {{
            padding: 12px 10px;
            text-align: left;
            font-size: 0.65rem;
            font-weight: 600;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 0.08em;
            border-bottom: 1px solid var(--border-color);
            white-space: nowrap;
        }}

        td {{
            padding: 12px 10px;
            border-bottom: 1px solid var(--border-color);
            color: var(--text-primary);
        }}

        tbody tr:last-child td {{
            border-bottom: none;
        }}

        tbody tr:hover {{
            background: var(--bg-hover);
        }}

        .stock-name {{
            font-weight: 600;
            color: var(--text-primary);
        }}

        .stock-code {{
            font-size: 0.7rem;
            color: var(--text-muted);
            font-family: "SF Mono", "Monaco", "Consolas", monospace;
        }}

        .num-value {{
            font-family: "SF Mono", "Monaco", "Consolas", monospace;
            text-align: right;
        }}

        .pct-value {{
            font-family: "SF Mono", "Monaco", "Consolas", monospace;
            text-align: right;
        }}

        .text-buy {{
            color: var(--accent-buy);
        }}

        .text-sell {{
            color: var(--accent-sell);
        }}

        /* Empty State */
        .empty-state {{
            text-align: center;
            padding: 40px 20px;
            color: var(--text-muted);
        }}

        .empty-state-icon {{
            font-size: 2.5rem;
            margin-bottom: 12px;
            opacity: 0.5;
        }}

        .empty-state-text {{
            font-size: 0.85rem;
        }}

        /* Commentary */
        .commentary-card {{
            background: linear-gradient(135deg, rgba(255, 165, 2, 0.1) 0%, rgba(255, 165, 2, 0.05) 100%);
            border: 1px solid rgba(255, 165, 2, 0.3);
            border-radius: var(--radius-lg);
            padding: 16px;
            box-shadow: var(--shadow-md);
        }}

        .commentary-content {{
            color: var(--text-secondary);
            font-size: 0.85rem;
            line-height: 1.7;
        }}

        /* Footer */
        .footer {{
            text-align: center;
            padding: 24px;
            color: var(--text-muted);
            font-size: 0.7rem;
            border-top: 1px solid var(--border-color);
            margin-top: 24px;
        }}

        /* Media Queries */
        @media (min-width: 768px) {{
            body {{
                padding: 20px;
            }}

            .wrapper {{
                max-width: 760px;
                margin: 0 auto;
            }}

            .header {{
                border-radius: var(--radius-lg);
                margin-bottom: 16px;
            }}

            .content {{
                padding: 0;
            }}

            .section {{
                margin-bottom: 20px;
            }}

            .summary-card,
            .chart-container,
            .table-wrapper,
            .commentary-card {{
                border-radius: var(--radius-lg);
            }}

            .total-asset-value {{
                font-size: 2.5rem;
            }}
        }}
    </style>
</head>
<body>
    <div class="wrapper">
        <header class="header">
            <div class="header-content">
                <div class="header-title">
                    <h1>📊 资产日报</h1>
                    <span class="header-meta">{data.report_date}</span>
                </div>
                <span class="account-badge">{str(data.account_id)[-6:]}</span>
            </div>
        </header>

        <main class="content">
            <!-- 今日概览 -->
            <section class="section">
                <div class="section-header">
                    <span class="section-icon">💰</span>
                    <span class="section-title">今日概览</span>
                </div>
                <div class="summary-card">
                    <div class="total-asset">
                        <div class="total-asset-label">总资产</div>
                        <div class="total-asset-value">¥{data.current_asset.total_asset:,.2f}</div>
                        <div class="total-asset-change {'change-positive' if daily_change >= 0 else 'change-negative'}">
                            {'📈' if daily_change >= 0 else '📉'}
                            {'+' if daily_change >= 0 else ''}¥{daily_change:,.2f}
                            ({'+' if daily_change_pct >= 0 else ''}{daily_change_pct:.2f}%)
                        </div>
                    </div>
                    <div class="summary-grid">
                        <div class="summary-item">
                            <div class="summary-item-label">持仓市值</div>
                            <div class="summary-item-value">¥{data.current_asset.market_value:,.2f}</div>
                        </div>
                        <div class="summary-item">
                            <div class="summary-item-label">可用资金</div>
                            <div class="summary-item-value">¥{data.current_asset.cash:,.2f}</div>
                        </div>
                    </div>
                </div>
            </section>

            <!-- 资产趋势 -->
            {chart_html}

            <!-- 持仓明细 -->
            <section class="section">
                <div class="section-header">
                    <span class="section-icon">📈</span>
                    <span class="section-title">持仓 Top 10</span>
                </div>
                {self._generate_positions_table(data.positions[:10])}
            </section>

            <!-- 今日成交 -->
            <section class="section">
                <div class="section-header">
                    <span class="section-icon">🤖</span>
                    <span class="section-title">今日成交</span>
                </div>
                {self._generate_trades_table(data.trades)}
            </section>

            <!-- 交易损耗统计 -->
            {self._generate_trading_costs_section(data)}

            <!-- 锐评 -->
            <section class="section">
                <div class="section-header">
                    <span class="section-icon">🗣️</span>
                    <span class="section-title">锐评</span>
                </div>
                <div class="commentary-card">
                    <div class="commentary-content">
                        {self._generate_commentary(data, daily_change, daily_change_pct)}
                    </div>
                </div>
            </section>
        </main>

        <footer class="footer">
            由 quant-panel 自动生成
        </footer>
    </div>
</body>
</html>
"""
        return html

    def _generate_positions_table(self, positions: List[PositionData]) -> str:
        """Generate HTML table for positions with profit/loss data."""
        if not positions:
            return self._empty_state("📭", "今日无持仓")

        total_value = sum(p.market_value for p in positions)

        rows = ""
        for i, pos in enumerate(positions, 1):
            pct = (pos.market_value / total_value * 100) if total_value > 0 else 0

            # Calculate profit/loss
            profit_amount = (pos.current_price - pos.cost_price) * pos.volume if pos.cost_price > 0 else 0
            profit_pct = ((pos.current_price - pos.cost_price) / pos.cost_price * 100) if pos.cost_price > 0 else 0

            # Profit/loss styling
            profit_class = "text-sell" if profit_amount >= 0 else "text-buy"
            profit_sign = "+" if profit_amount >= 0 else ""

            # Format prices
            cost_price_str = f"¥{pos.cost_price:.3f}" if pos.cost_price > 0 else "-"
            current_price_str = f"¥{pos.current_price:.3f}" if pos.current_price > 0 else "-"
            profit_str = f"{profit_sign}¥{profit_amount:,.2f}<br>({profit_sign}{profit_pct:.2f}%)" if pos.cost_price > 0 else "-"

            rows += f"""
            <tr>
                <td><span class="stock-name">{pos.stock_name}</span><br><span class="stock-code">{pos.stock_code}</span></td>
                <td class="num-value">{pos.volume:,}</td>
                <td class="num-value">{cost_price_str}</td>
                <td class="num-value">{current_price_str}</td>
                <td class="num-value">¥{pos.market_value:,.0f}</td>
                <td class="num-value {profit_class}">{profit_str}</td>
                <td class="pct-value">{pct:.1f}%</td>
            </tr>
            """

        return f"""
        <div class="table-wrapper">
            <div class="table-scroll">
                <table>
                    <thead>
                        <tr>
                            <th>名称 / 代码</th>
                            <th style="text-align: right;">数量</th>
                            <th style="text-align: right;">成本价</th>
                            <th style="text-align: right;">现价</th>
                            <th style="text-align: right;">市值</th>
                            <th style="text-align: right;">盈亏</th>
                            <th style="text-align: right;">占比</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows}
                    </tbody>
                </table>
            </div>
        </div>
        """

    def _generate_trades_table(self, trades: List[dict]) -> str:
        """Generate HTML table for trades with costs."""
        if not trades:
            return self._empty_state("📭", "今日无成交")

        rows = ""
        total_cost = 0.0
        for trade in trades:
            direction_class = "text-buy" if trade.get("direction") == "buy" else "text-sell"
            direction_text = "买入" if trade.get("direction") == "buy" else "卖出"
            cost = trade.get("total_cost", 0.0)
            total_cost += cost

            rows += f"""
            <tr>
                <td><span class="stock-name">{trade.get('stock_name', '-')}</span><br><span class="stock-code">{trade.get('stock_code', '-')}</span></td>
                <td class="{direction_class}">{direction_text}</td>
                <td class="num-value">{trade.get('volume', 0):,}</td>
                <td class="num-value">¥{trade.get('price', 0):.2f}</td>
                <td class="num-value">¥{trade.get('amount', 0):,.2f}</td>
                <td class="num-value text-buy">¥{cost:.2f}</td>
            </tr>
            """

        # Add summary row
        rows += f"""
        <tr style="background: var(--bg-secondary); font-weight: bold;">
            <td colspan="5" style="text-align: right;">今日交易损耗合计</td>
            <td class="num-value text-buy">¥{total_cost:.2f}</td>
        </tr>
        """

        return f"""
        <div class="table-wrapper">
            <div class="table-scroll">
                <table>
                    <thead>
                        <tr>
                            <th>名称 / 代码</th>
                            <th>方向</th>
                            <th style="text-align: right;">数量</th>
                            <th style="text-align: right;">价格</th>
                            <th style="text-align: right;">金额</th>
                            <th style="text-align: right;">损耗</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows}
                    </tbody>
                </table>
            </div>
        </div>
        """

    def _empty_state(self, icon: str, text: str) -> str:
        """Generate empty state HTML."""
        return f"""
        <div class="table-wrapper">
            <div class="empty-state">
                <div class="empty-state-icon">{icon}</div>
                <div class="empty-state-text">{text}</div>
            </div>
        </div>
        """

    def _generate_commentary(
        self, data: ReportData, daily_change: float, daily_change_pct: float
    ) -> str:
        """Generate commentary based on data."""
        if daily_change > 0:
            return f'今天跟着大盘喝了口汤，<span class="text-sell">+{daily_change_pct:.2f}%</span> 的收益中规中矩。持仓表现尚可，继续保持。'
        elif daily_change < 0:
            return f'今天市场回调，<span class="text-buy">{daily_change_pct:.2f}%</span> 的跌幅在接受范围内。别慌，长期投资看的是大趋势。'
        else:
            return "今天波澜不惊，资产没有变化。有时候不操作就是最好的操作。"

    def _generate_trading_costs_section(self, data: ReportData) -> str:
        """Generate trading costs section HTML."""
        daily_costs = data.daily_trading_costs
        cumulative_costs = data.cumulative_trading_costs

        # Skip section if no trading costs
        if daily_costs.get("total_cost", 0) == 0 and cumulative_costs.get("total_cost", 0) == 0:
            return ""

        return f"""
            <section class="section">
                <div class="section-header">
                    <span class="section-icon">💸</span>
                    <span class="section-title">交易损耗统计</span>
                </div>
                <div class="summary-card">
                    <div class="summary-grid">
                        <div class="summary-item">
                            <div class="summary-item-label">今日损耗</div>
                            <div class="summary-item-value text-buy">¥{daily_costs.get('total_cost', 0):,.2f}</div>
                            <div class="summary-item-sub">
                                佣金 ¥{daily_costs.get('commission', 0):,.2f} | 印花税 ¥{daily_costs.get('stamp_duty', 0):,.2f} | 过户费 ¥{daily_costs.get('transfer_fee', 0):,.2f}
                            </div>
                        </div>
                        <div class="summary-item">
                            <div class="summary-item-label">累计损耗</div>
                            <div class="summary-item-value text-buy">¥{cumulative_costs.get('total_cost', 0):,.2f}</div>
                            <div class="summary-item-sub">
                                佣金 ¥{cumulative_costs.get('total_commission', 0):,.2f} | 印花税 ¥{cumulative_costs.get('total_stamp_duty', 0):,.2f} | 过户费 ¥{cumulative_costs.get('total_transfer_fee', 0):,.2f}
                            </div>
                        </div>
                    </div>
                </div>
            </section>
            """

    def generate_asset_chart(
        self,
        history: List[DailySummary],
        width: int = 10,
        height: int = 5,
    ) -> Optional[str]:
        """Generate asset trend chart as base64 encoded PNG.

        Args:
            history: List of daily summaries
            width: Figure width in inches
            height: Figure height in inches

        Returns:
            Base64 encoded PNG string or None if insufficient data
        """
        if len(history) < 2:
            return None

        dates = [h.date for h in history]
        assets = [h.total_asset for h in history]
        market_values = [h.market_value for h in history]
        cash = [h.cash for h in history]

        fig, ax = plt.subplots(figsize=(width, height), dpi=150)
        fig.patch.set_facecolor('#1a1a25')
        ax.set_facecolor('#1a1a25')

        ax.plot(dates, assets, label='总资产', linewidth=2.5, color='#3498db', marker='o', markersize=6)
        ax.plot(dates, market_values, label='持仓市值', linewidth=2.5, color='#e74c3c', marker='s', markersize=5)
        ax.plot(dates, cash, label='可用资金', linewidth=2.5, color='#2ed573', linestyle='--', markersize=4)

        ax.set_xlabel('日期', fontsize=11, color='#a0a0b0')
        ax.set_ylabel('金额 (元)', fontsize=11, color='#a0a0b0')

        ax.legend(loc='upper left', facecolor='#252535', edgecolor='#2a2a3a', labelcolor='#ffffff', fontsize=10)
        ax.grid(True, alpha=0.2, color='#3a3a4a')

        # Format y-axis as currency
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'¥{x/10000:.0f}万'))

        # Style tick labels
        ax.tick_params(colors='#a0a0b0', labelsize=10)

        for spine in ax.spines.values():
            spine.set_color('#2a2a3a')

        plt.tight_layout()

        # Save to buffer
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, facecolor=fig.get_facecolor(), edgecolor='none')
        buf.seek(0)

        # Encode as base64
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')

        plt.close(fig)

        return img_base64
