"""Tests for report module."""

from datetime import date, timedelta
from unittest.mock import Mock, patch

import pytest

from quant_panel.collector import PositionData
from quant_panel.db import DailySummary
from quant_panel.report import ReportData, ReportGenerator


class TestReportGenerator:
    """Test suite for ReportGenerator."""

    @pytest.fixture
    def generator(self):
        """Create a report generator."""
        return ReportGenerator()

    @pytest.fixture
    def sample_data(self):
        """Create sample report data."""
        today = date.today()
        yesterday = today - timedelta(days=1)

        current = DailySummary(
            date=today,
            account_id="TEST_ACCOUNT_ID",
            total_asset=150000.0,
            cash=50000.0,
            market_value=100000.0,
        )

        previous = DailySummary(
            date=yesterday,
            account_id="TEST_ACCOUNT_ID",
            total_asset=145000.0,
            cash=45000.0,
            market_value=100000.0,
        )

        positions = [
            PositionData(
                account_id="TEST_ACCOUNT_ID",
                stock_code="510300.SH",
                stock_name="沪深300ETF",
                volume=1000,
                market_value=35000.0,
                cost_price=3.4,
                current_price=3.5,
            ),
            PositionData(
                account_id="TEST_ACCOUNT_ID",
                stock_code="000001.SZ",
                stock_name="平安银行",
                volume=500,
                market_value=5000.0,
                cost_price=10.0,
                current_price=10.0,
            ),
        ]

        trades = [
            {
                "account_id": "TEST_ACCOUNT_ID",
                "stock_code": "510300.SH",
                "stock_name": "沪深300ETF",
                "traded_time": "10:30:00",
                "direction": "buy",
                "volume": 100,
                "price": 3.5,
                "amount": 350.0,
                "total_cost": 5.1,
            }
        ]

        return ReportData(
            account_id="TEST_ACCOUNT_ID",
            report_date=today,
            current_asset=current,
            previous_asset=previous,
            positions=positions,
            trades=trades,
        )

    def test_generate_report_structure(self, generator, sample_data):
        """Test report HTML structure."""
        html = generator.generate_report(sample_data)

        assert "资产日报" in html
        assert "TEST_ACCOUNT_ID" in html
        assert "¥150,000.00" in html or "¥150,000.0" in html
        assert "沪深300ETF" in html
        assert "平安银行" in html

    def test_generate_report_with_no_previous(self, generator):
        """Test report without previous day data."""
        today = date.today()

        data = ReportData(
            account_id="TEST_ACCOUNT_ID",
            report_date=today,
            current_asset=DailySummary(
                date=today,
                account_id="TEST_ACCOUNT_ID",
                total_asset=150000.0,
                cash=50000.0,
                market_value=100000.0,
            ),
            previous_asset=None,
            positions=[],
            trades=[],
        )

        html = generator.generate_report(data)

        assert "资产日报" in html
        assert "¥150,000" in html

    def test_generate_positions_table(self, generator, sample_data):
        """Test positions table generation."""
        html = generator.generate_report(sample_data)

        assert "持仓 Top 10" in html
        assert "510300.SH" in html
        assert "沪深300ETF" in html
        assert "000001.SZ" in html
        assert "平安银行" in html

    def test_generate_trades_table(self, generator, sample_data):
        """Test trades table generation."""
        html = generator.generate_report(sample_data)

        assert "今日成交" in html
        assert "买入" in html
        assert "¥350.00" in html  # amount
        assert "损耗" in html  # new column

    def test_generate_trades_table_empty(self, generator):
        """Test trades table with no trades."""
        today = date.today()

        data = ReportData(
            account_id="TEST_ACCOUNT_ID",
            report_date=today,
            current_asset=DailySummary(
                date=today,
                account_id="TEST_ACCOUNT_ID",
                total_asset=150000.0,
                cash=50000.0,
                market_value=100000.0,
            ),
            previous_asset=None,
            positions=[],
            trades=[],
        )

        html = generator.generate_report(data)

        assert "今日无成交" in html

    def test_commentary_positive(self, generator):
        """Test commentary for positive change."""
        today = date.today()

        data = ReportData(
            account_id="TEST_ACCOUNT_ID",
            report_date=today,
            current_asset=DailySummary(
                date=today,
                account_id="TEST_ACCOUNT_ID",
                total_asset=150000.0,
                cash=50000.0,
                market_value=100000.0,
            ),
            previous_asset=DailySummary(
                date=today - timedelta(days=1),
                account_id="TEST_ACCOUNT_ID",
                total_asset=145000.0,
                cash=45000.0,
                market_value=100000.0,
            ),
            positions=[],
            trades=[],
        )

        html = generator.generate_report(data)

        assert "喝了口汤" in html or "收益" in html

    def test_commentary_negative(self, generator):
        """Test commentary for negative change."""
        today = date.today()

        data = ReportData(
            account_id="TEST_ACCOUNT_ID",
            report_date=today,
            current_asset=DailySummary(
                date=today,
                account_id="TEST_ACCOUNT_ID",
                total_asset=140000.0,
                cash=40000.0,
                market_value=100000.0,
            ),
            previous_asset=DailySummary(
                date=today - timedelta(days=1),
                account_id="TEST_ACCOUNT_ID",
                total_asset=145000.0,
                cash=45000.0,
                market_value=100000.0,
            ),
            positions=[],
            trades=[],
        )

        html = generator.generate_report(data)

        assert "回调" in html or "别慌" in html or "跌幅" in html

    def test_generate_asset_chart_with_data(self, generator):
        """Test chart generation with sufficient data."""
        history = [
            DailySummary(
                date=date.today() - timedelta(days=i),
                account_id="TEST_ACCOUNT_ID",
                total_asset=150000.0 - i * 1000,
                cash=50000.0,
                market_value=100000.0 - i * 1000,
            )
            for i in range(5, 0, -1)
        ]

        result = generator.generate_asset_chart(history)

        assert result is not None
        assert isinstance(result, str)
        # Should be base64 encoded PNG

    def test_generate_asset_chart_insufficient_data(self, generator):
        """Test chart generation with insufficient data."""
        history = [
            DailySummary(
                date=date.today(),
                account_id="TEST_ACCOUNT_ID",
                total_asset=150000.0,
                cash=50000.0,
                market_value=100000.0,
            )
        ]

        result = generator.generate_asset_chart(history)

        assert result is None

    def test_generate_asset_chart_empty(self, generator):
        """Test chart generation with empty data."""
        result = generator.generate_asset_chart([])

        assert result is None
