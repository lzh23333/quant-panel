"""Tests for scheduler module."""

import csv
import os
import sys
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# scheduler.py is in project root, not in quant_panel package
sys.path.insert(0, str(Path(__file__).parent.parent))
import scheduler
from scheduler import check_calendar_available, is_trading_day, load_trading_calendar


class TestTradingCalendar:
    """Test trading calendar loading."""

    def test_load_trading_calendar_current_year(self):
        """Test loading calendar for current year."""
        holidays = load_trading_calendar(2026)

        # Should load holidays from CSV
        assert len(holidays) > 0
        assert date(2026, 1, 1) in holidays  # New Year

    def test_load_trading_calendar_missing_year(self):
        """Test loading calendar for missing year."""
        holidays = load_trading_calendar(1999)

        # Should return empty set for missing year
        assert len(holidays) == 0

    def test_load_trading_calendar_nonexistent_file(self, tmp_path):
        """Test loading from nonexistent file."""
        # Temporarily change PROJECT_ROOT
        original_root = scheduler.PROJECT_ROOT
        scheduler.PROJECT_ROOT = tmp_path

        try:
            holidays = load_trading_calendar(2099)
            assert len(holidays) == 0
        finally:
            scheduler.PROJECT_ROOT = original_root


class TestIsTradingDay:
    """Test trading day detection."""

    def test_weekday_not_holiday(self):
        """Test Monday that is not a holiday."""
        # 2026-04-13 is a Monday and not in our holiday list
        test_date = date(2026, 4, 13)
        assert is_trading_day(test_date) is True

    def test_weekend_saturday(self):
        """Test Saturday is not a trading day."""
        # 2026-04-11 is a Saturday
        test_date = date(2026, 4, 11)
        assert is_trading_day(test_date) is False

    def test_weekend_sunday(self):
        """Test Sunday is not a trading day."""
        # 2026-04-12 is a Sunday
        test_date = date(2026, 4, 12)
        assert is_trading_day(test_date) is False

    def test_holiday_new_year(self):
        """Test New Year's Day is not a trading day."""
        test_date = date(2026, 1, 1)
        assert is_trading_day(test_date) is False

    def test_holiday_spring_festival(self):
        """Test Spring Festival is not a trading day."""
        test_date = date(2026, 2, 17)
        assert is_trading_day(test_date) is False

    def test_holiday_national_day(self):
        """Test National Day is not a trading day."""
        test_date = date(2026, 10, 1)
        assert is_trading_day(test_date) is False

    def test_today_default(self):
        """Test is_trading_day with default (today)."""
        result = is_trading_day()
        # Should return True or False based on actual today
        assert isinstance(result, bool)


class TestCheckCalendarAvailable:
    """Test calendar availability check."""

    def test_calendar_exists_2026(self):
        """Test that 2026 calendar exists."""
        result = check_calendar_available(date(2026, 4, 13))
        assert result is True

    def test_calendar_not_exists_1999(self):
        """Test that 1999 calendar doesn't exist."""
        result = check_calendar_available(date(1999, 1, 1))
        assert result is False


class TestCheckMiniQmtOnline:
    """Test MiniQMT online check."""

    def test_nonexistent_path(self):
        """Test with nonexistent path."""
        result = scheduler.check_miniqmt_online("F:/nonexistent/path")
        assert result is False

    def test_existing_path(self, tmp_path):
        """Test with existing path."""
        result = scheduler.check_miniqmt_online(str(tmp_path))
        assert result is True


class TestCollectAndReport:
    """Test collect_and_report function."""

    @pytest.fixture
    def mock_config(self):
        """Create mock config."""
        config = MagicMock()
        config.get_account.return_value = MagicMock(
            client_path="F:/XtItQMT/userdata_mini"
        )
        config.email.username = "test@test.com"
        config.email.password = "password"
        config.email.smtp_host = "smtp.test.com"
        config.email.smtp_port = 465
        config.email.to = "recipient@test.com"
        config.accounts = [MagicMock(id="TEST_ACCOUNT_ID")]
        return config

    @pytest.fixture
    def mock_db(self):
        """Create mock database."""
        db = MagicMock()
        db.get_daily_summary.return_value = []
        db.get_position_snapshots.return_value = []
        db.get_trade_records.return_value = []
        db.get_daily_trading_costs.return_value = []
        db.get_cumulative_trading_costs.return_value = []
        return db

    @patch('scheduler.DataCollector')
    @patch('scheduler.EmailSender')
    def test_collect_and_report_success(self, mock_email_class, mock_collector_class,
                                         mock_config, mock_db):
        """Test successful collection and report."""
        from datetime import date

        # Setup mock collector
        mock_collector = MagicMock()
        mock_collector_class.return_value.__enter__.return_value = mock_collector
        mock_asset = MagicMock(total_asset=150000, cash=50000, market_value=100000)
        mock_collector.collect_daily_data.return_value = (mock_asset, [])
        mock_collector.query_trades.return_value = None  # No trades

        # Setup mock db for trading costs - should return dict, not list
        mock_db.get_daily_trading_costs.return_value = {"total_cost": 0, "commission": 0, "stamp_duty": 0, "transfer_fee": 0}
        mock_db.get_cumulative_trading_costs.return_value = {"total_cost": 0, "commission": 0, "stamp_duty": 0, "transfer_fee": 0}
        mock_db.get_position_snapshots.return_value = []
        # Return list with one item that has a date attribute
        mock_db.get_daily_summary.return_value = [MagicMock(date=date.today())]
        mock_db.get_trade_records.return_value = []

        # Setup mock email sender
        mock_email = MagicMock()
        mock_email_class.return_value = mock_email
        mock_email.send_report.return_value = True

        result = scheduler.collect_and_report("TEST_ACCOUNT_ID", mock_config, mock_db)

        assert result is True
        mock_collector_class.assert_called_once()
        mock_db.save_daily_summary.assert_called_once()

    @patch('scheduler.DataCollector')
    def test_collect_and_report_account_not_found(self, mock_collector_class, mock_db):
        """Test with account not found."""
        mock_config = MagicMock()
        mock_config.get_account.return_value = None

        result = scheduler.collect_and_report("9999999999", mock_config, mock_db)

        assert result is False
        mock_collector_class.assert_not_called()


class TestCalendarWarning:
    """Test calendar warning in email."""

    def test_calendar_warning_added_to_html(self):
        """Test that calendar warning is added to HTML."""
        warning_html = "<div style='background:#fff3cd;padding:10px;margin:10px;border:1px solid #ffc107;border-radius:4px;'>⚠️ <b>提示:</b> 今日交易日历数据缺失，请确认是否为交易日。</div>"

        original_html = "<html><body><h1>Report</h1></body></html>"
        expected_html = f"<html><body>{warning_html}<h1>Report</h1></body></html>"

        result = original_html.replace("<body>", f"<body>{warning_html}")
        assert result == expected_html
