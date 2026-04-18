"""Tests for collector module.

Uses mocking to test without requiring real MiniQMT connection.
"""

from unittest.mock import MagicMock, Mock, patch

import pytest

from quant_panel.collector import AssetData, DataCollector, PositionData


class TestDataCollector:
    """Test suite for DataCollector class."""

    @pytest.fixture
    def mock_xt_trader(self):
        """Create a mock XtQuantTrader."""
        mock = MagicMock()
        mock.connect.return_value = 0
        mock.subscribe.return_value = 0
        return mock

    @pytest.fixture
    def collector(self, mock_xt_trader):
        """Create a DataCollector with mocked trader."""
        with patch("quant_panel.collector.XtQuantTrader") as mock_class:
            mock_class.return_value = mock_xt_trader
            collector = DataCollector(
                client_path="F:/XtItQMT/userdata_mini",
                account_id="TEST_ACCOUNT_ID",
            )
            yield collector

    def test_init(self):
        """Test collector initialization."""
        collector = DataCollector(
            client_path="F:/XtItQMT/userdata_mini",
            account_id="TEST_ACCOUNT_ID",
        )
        assert collector.client_path == "F:/XtItQMT/userdata_mini"
        assert collector.account_id_str == "TEST_ACCOUNT_ID"
        assert not collector._connected

    def test_connect_success(self, collector, mock_xt_trader):
        """Test successful connection."""
        result = collector.connect()

        assert result is True
        assert collector._connected is True
        mock_xt_trader.start.assert_called_once()
        mock_xt_trader.connect.assert_called_once()
        # No subscribe() call - matches MiniQMT actual usage pattern

    def test_connect_failure(self, collector, mock_xt_trader):
        """Test connection failure."""
        mock_xt_trader.connect.return_value = -1

        with pytest.raises(ConnectionError) as exc_info:
            collector.connect()

        assert "Failed to connect" in str(exc_info.value)
        assert collector._connected is False

    def test_connect_subscribe_failure(self, collector, mock_xt_trader):
        """Test that subscribe is not called (we don't use it)."""
        # This test verifies that subscribe() is NOT called after connect
        # The collector should work without subscribe
        result = collector.connect()

        # Verify subscribe was not called
        mock_xt_trader.subscribe.assert_not_called()
        assert result is True

    def test_disconnect(self, collector, mock_xt_trader):
        """Test disconnection."""
        collector.connect()
        collector.disconnect()

        mock_xt_trader.stop.assert_called_once()
        assert collector._connected is False

    def test_query_asset_success(self, collector, mock_xt_trader):
        """Test successful asset query."""
        # Mock asset result
        mock_asset = Mock()
        mock_asset.total_asset = 150000.0
        mock_asset.cash = 50000.0
        mock_asset.market_value = 100000.0
        mock_xt_trader.query_stock_asset.return_value = mock_asset

        collector.connect()
        result = collector.query_asset()

        assert result is not None
        assert result.account_id == "TEST_ACCOUNT_ID"
        assert result.total_asset == 150000.0
        assert result.cash == 50000.0
        assert result.market_value == 100000.0

    def test_query_asset_none(self, collector, mock_xt_trader):
        """Test asset query returning None."""
        mock_xt_trader.query_stock_asset.return_value = None

        collector.connect()
        result = collector.query_asset()

        assert result is None

    def test_query_asset_not_connected(self, collector):
        """Test asset query without connection."""
        with pytest.raises(ConnectionError):
            collector.query_asset()

    def test_query_positions_success(self, collector, mock_xt_trader):
        """Test successful positions query."""
        # Mock position results
        mock_pos1 = Mock()
        mock_pos1.stock_code = "510300.SH"
        mock_pos1.instrument_name = "沪深300ETF"
        mock_pos1.volume = 1000
        mock_pos1.market_value = 35000.0

        mock_pos2 = Mock()
        mock_pos2.stock_code = "000001.SZ"
        mock_pos2.instrument_name = ""
        mock_pos2.volume = 500
        mock_pos2.market_value = 5000.0

        mock_xt_trader.query_stock_positions.return_value = [mock_pos1, mock_pos2]

        collector.connect()
        results = collector.query_positions()

        assert len(results) == 2
        assert results[0].stock_code == "510300.SH"
        assert results[0].stock_name == "沪深300ETF"
        assert results[0].volume == 1000
        assert results[1].stock_name == "000001.SZ"  # Falls back to code when name is empty

    def test_query_positions_empty(self, collector, mock_xt_trader):
        """Test positions query returning empty list."""
        mock_xt_trader.query_stock_positions.return_value = None

        collector.connect()
        results = collector.query_positions()

        assert results == []

    def test_query_trades_success(self, collector, mock_xt_trader):
        """Test successful trades query."""
        # Mock order results (query_trades uses query_stock_orders)
        mock_order = Mock()
        mock_order.stock_code = "510300.SH"
        mock_order.order_id = 12345
        mock_order.order_sysid = "SYS123"
        mock_order.order_time = 20260410103000  # YYYYMMDDHHMMSS format
        mock_order.direction = 0  # buy
        mock_order.traded_volume = 100
        mock_order.traded_price = 3.5
        mock_order.order_status = 50  # filled

        mock_xt_trader.query_stock_orders.return_value = [mock_order]

        collector.connect()
        results = collector.query_trades()

        assert len(results) == 1
        assert results[0]["stock_code"] == "510300.SH"
        assert results[0]["direction"] == "buy"
        assert results[0]["volume"] == 100

    def test_query_trades_sell_direction(self, collector, mock_xt_trader):
        """Test trades query with sell direction."""
        mock_order = Mock()
        mock_order.stock_code = "000001.SZ"
        mock_order.order_id = 67890
        mock_order.order_sysid = "SYS456"
        mock_order.order_time = 20260410140000
        mock_order.direction = 1  # sell
        mock_order.traded_volume = 200
        mock_order.traded_price = 10.0
        mock_order.order_status = 50

        mock_xt_trader.query_stock_orders.return_value = [mock_order]

        collector.connect()
        results = collector.query_trades()

        assert results[0]["direction"] == "sell"

    def test_collect_daily_data(self, collector, mock_xt_trader):
        """Test daily data collection."""
        # Mock asset
        mock_asset = Mock()
        mock_asset.total_asset = 150000.0
        mock_asset.cash = 50000.0
        mock_asset.market_value = 100000.0
        mock_xt_trader.query_stock_asset.return_value = mock_asset

        # Mock positions
        mock_pos = Mock()
        mock_pos.stock_code = "510300.SH"
        mock_pos.instrument_name = "沪深300ETF"
        mock_pos.volume = 1000
        mock_pos.market_value = 35000.0
        mock_xt_trader.query_stock_positions.return_value = [mock_pos]

        collector.connect()
        asset, positions = collector.collect_daily_data()

        assert asset is not None
        assert asset.total_asset == 150000.0
        assert len(positions) == 1
        assert positions[0].stock_code == "510300.SH"

    def test_context_manager(self, mock_xt_trader):
        """Test context manager usage."""
        with patch("quant_panel.collector.XtQuantTrader") as mock_class:
            mock_class.return_value = mock_xt_trader

            with DataCollector(
                client_path="F:/XtItQMT/userdata_mini",
                account_id="TEST_ACCOUNT_ID",
            ) as collector:
                assert collector._connected is True

            # After exiting context, should be disconnected
            assert collector._connected is False
            mock_xt_trader.stop.assert_called_once()

    def test_forbidden_method_blocked(self, collector):
        """Test that trading methods are blocked."""
        forbidden_methods = [
            "order_stock",
            "order_stock_async",
            "cancel_order_stock",
            "fund_transfer",
        ]

        for method in forbidden_methods:
            with pytest.raises(PermissionError) as exc_info:
                getattr(collector, method)

            assert "STRICTLY FORBIDDEN" in str(exc_info.value)
            assert method in str(exc_info.value)

    def test_unknown_attribute_raises_error(self, collector):
        """Test that unknown attributes raise AttributeError."""
        with pytest.raises(AttributeError):
            collector.unknown_method
