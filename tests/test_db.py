"""Tests for database module."""

import os
import tempfile
from datetime import date, timedelta

import pytest

from quant_panel.db import Database, DailySummary, PositionSnapshot


class TestDatabase:
    """Test suite for Database class."""

    @pytest.fixture
    def db(self):
        """Create a temporary database for testing."""
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        db = Database(db_path)
        yield db
        os.unlink(db_path)

    def test_init_creates_tables(self, db):
        """Test that initialization creates required tables."""
        # Tables should exist after initialization
        with db._get_connection() as conn:
            cursor = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            tables = {row["name"] for row in cursor.fetchall()}

        assert "daily_summary" in tables
        assert "position_snapshot" in tables

    def test_save_daily_summary(self, db):
        """Test saving daily summary."""
        today = date.today()
        result = db.save_daily_summary(
            record_date=today,
            account_id="TEST_ACCOUNT_ID",
            total_asset=150000.0,
            cash=50000.0,
            market_value=100000.0,
        )
        assert result is True

        # Verify data was saved
        summaries = db.get_daily_summary("TEST_ACCOUNT_ID")
        assert len(summaries) == 1
        assert summaries[0].total_asset == 150000.0
        assert summaries[0].cash == 50000.0

    def test_save_daily_summary_update(self, db):
        """Test that saving same date updates existing record."""
        today = date.today()

        # First save
        db.save_daily_summary(today, "TEST_ACCOUNT_ID", 100000.0, 50000.0, 50000.0)

        # Second save (should update)
        db.save_daily_summary(today, "TEST_ACCOUNT_ID", 150000.0, 60000.0, 90000.0)

        # Should only have one record
        summaries = db.get_daily_summary("TEST_ACCOUNT_ID")
        assert len(summaries) == 1
        assert summaries[0].total_asset == 150000.0

    def test_get_daily_summary_with_date_range(self, db):
        """Test getting daily summary with date range."""
        base_date = date.today() - timedelta(days=5)

        # Insert 5 days of data
        for i in range(5):
            record_date = base_date + timedelta(days=i)
            db.save_daily_summary(
                record_date, "TEST_ACCOUNT_ID", 100000.0 + i * 1000, 50000.0, 50000.0 + i * 1000
            )

        # Get last 3 days
        start = base_date + timedelta(days=2)
        end = base_date + timedelta(days=4)
        summaries = db.get_daily_summary("TEST_ACCOUNT_ID", start, end)

        assert len(summaries) == 3
        assert summaries[0].date == start
        assert summaries[-1].date == end

    def test_get_latest_summary(self, db):
        """Test getting latest summary."""
        today = date.today()
        yesterday = today - timedelta(days=1)

        db.save_daily_summary(yesterday, "TEST_ACCOUNT_ID", 100000.0, 50000.0, 50000.0)
        db.save_daily_summary(today, "TEST_ACCOUNT_ID", 150000.0, 60000.0, 90000.0)

        latest = db.get_latest_summary("TEST_ACCOUNT_ID")
        assert latest is not None
        assert latest.date == today
        assert latest.total_asset == 150000.0

    def test_get_latest_summary_no_data(self, db):
        """Test getting latest summary when no data exists."""
        latest = db.get_latest_summary("TEST_ACCOUNT_ID")
        assert latest is None

    def test_save_position_snapshot(self, db):
        """Test saving position snapshot."""
        today = date.today()
        result = db.save_position_snapshot(
            record_date=today,
            account_id="TEST_ACCOUNT_ID",
            stock_code="510300.SH",
            stock_name="沪深300ETF",
            volume=1000,
            market_value=35000.0,
        )
        assert result is True

        # Verify data was saved
        positions = db.get_position_snapshots("TEST_ACCOUNT_ID", today)
        assert len(positions) == 1
        assert positions[0].stock_code == "510300.SH"
        assert positions[0].volume == 1000

    def test_get_position_snapshots_sorted(self, db):
        """Test that position snapshots are sorted by market value."""
        today = date.today()

        # Insert positions with different market values
        positions_data = [
            ("000001.SZ", "平安银行", 500, 5000.0),
            ("510300.SH", "沪深300ETF", 1000, 35000.0),
            ("000858.SZ", "五粮液", 100, 15000.0),
        ]

        for code, name, vol, mv in positions_data:
            db.save_position_snapshot(today, "TEST_ACCOUNT_ID", code, name, vol, mv)

        positions = db.get_position_snapshots("TEST_ACCOUNT_ID", today)

        # Should be sorted by market_value DESC
        assert len(positions) == 3
        assert positions[0].stock_code == "510300.SH"  # 35000
        assert positions[1].stock_code == "000858.SZ"  # 15000
        assert positions[2].stock_code == "000001.SZ"  # 5000

    def test_get_available_dates(self, db):
        """Test getting available dates."""
        base_date = date.today()

        # Insert data for 3 different dates
        for i in range(3):
            record_date = base_date - timedelta(days=i)
            db.save_daily_summary(
                record_date, "TEST_ACCOUNT_ID", 100000.0, 50000.0, 50000.0
            )

        dates = db.get_available_dates("TEST_ACCOUNT_ID")
        assert len(dates) == 3
        # Should be sorted ascending
        assert dates[0] < dates[1] < dates[2]

    def test_multiple_accounts_isolation(self, db):
        """Test that data for different accounts is isolated."""
        today = date.today()

        db.save_daily_summary(today, "TEST_ACCOUNT_ID", 150000.0, 50000.0, 100000.0)
        db.save_daily_summary(today, "ANOTHER_ACCOUNT_ID", 200000.0, 80000.0, 120000.0)

        summaries_1 = db.get_daily_summary("TEST_ACCOUNT_ID")
        summaries_2 = db.get_daily_summary("ANOTHER_ACCOUNT_ID")

        assert len(summaries_1) == 1
        assert len(summaries_2) == 1
        assert summaries_1[0].total_asset == 150000.0
        assert summaries_2[0].total_asset == 200000.0
