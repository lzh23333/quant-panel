"""Tests for Feishu sender module.

Uses mocks to test card JSON generation without network calls.
"""

import json
from datetime import date
from unittest.mock import MagicMock, patch

import pytest

from quant_panel.config import FeishuConfig
from quant_panel.db import DailySummary
from quant_panel.feishu_sender import CARD_MAX_BYTES, FeishuSender
from quant_panel.report import ReportData


# ── Helpers ───────────────────────────────────────────────────────────────


def make_config(**overrides) -> FeishuConfig:
    """Create a FeishuConfig with overrides applied."""
    defaults = {
        "app_id": "cli_test",
        "app_secret": "secret_test",
        "receive_id_type": "open_id",
        "receive_ids": ["ou_test123"],
        "chart_enabled": True,
        "chart_days": 60,
    }
    defaults.update(overrides)
    return FeishuConfig(**defaults)


def make_daily_summary(total=1000000.0, cash=200000.0, market_value=800000.0) -> DailySummary:
    """Create a DailySummary for testing."""
    return DailySummary(
        date=date.today(),
        account_id="8884033849",
        total_asset=total,
        cash=cash,
        market_value=market_value,
    )


def make_position(stock_code="600519.SH", stock_name="贵州茅台",
                  volume=100, market_value=180000.0,
                  cost_price=1700.0, current_price=1800.0):
    """Create a PositionData for testing."""
    from quant_panel.collector import PositionData
    return PositionData(
        account_id="8884033849",
        stock_code=stock_code,
        stock_name=stock_name,
        volume=volume,
        market_value=market_value,
        cost_price=cost_price,
        current_price=current_price,
    )


def make_trade(direction="buy", amount=50000.0, total_cost=15.0, **overrides):
    """Create a trade dict for testing."""
    trade = {
        "stock_code": "600519.SH",
        "stock_name": "贵州茅台",
        "direction": direction,
        "volume": 100,
        "price": 1700.0,
        "amount": amount,
        "total_cost": total_cost,
    }
    trade.update(overrides)
    return trade


def make_report_data(**overrides) -> ReportData:
    """Create a ReportData for testing with sensible defaults."""
    defaults = {
        "account_id": "8884033849",
        "report_date": date.today(),
        "current_asset": make_daily_summary(),
        "previous_asset": make_daily_summary(total=990000.0, cash=190000.0, market_value=800000.0),
        "positions": [
            make_position("600519.SH", "贵州茅台", 100, 180000.0, 1700.0, 1800.0),
            make_position("000858.SZ", "五粮液", 200, 80000.0, 150.0, 160.0),
            make_position("601318.SH", "中国平安", 500, 60000.0, 45.0, 48.0),
        ],
        "trades": [
            make_trade("buy", 170000.0, 5.0),
            make_trade("sell", 38000.0, 12.0),
        ],
        "daily_trading_costs": {
            "commission": 10.0, "stamp_duty": 5.0, "transfer_fee": 2.0, "total_cost": 17.0,
        },
        "cumulative_trading_costs": {
            "total_commission": 100.0, "total_stamp_duty": 50.0,
            "total_transfer_fee": 20.0, "total_cost": 170.0,
        },
    }
    defaults.update(overrides)
    return ReportData(**defaults)


# ── Tests: Configuration ──────────────────────────────────────────────────


class TestFeishuConfig:
    """Tests for FeishuConfig and FeishuSender initialisation."""

    def test_missing_app_id_raises(self):
        with pytest.raises(ValueError, match="app_id"):
            FeishuSender(make_config(app_id=""))

    def test_missing_app_secret_raises(self):
        with pytest.raises(ValueError, match="app_secret"):
            FeishuSender(make_config(app_secret=""))

    def test_none_config_raises(self):
        with pytest.raises(ValueError):
            FeishuSender(None)

    def test_valid_config_ok(self):
        sender = FeishuSender(make_config())
        assert sender.config.app_id == "cli_test"


# ── Tests: Card structure ─────────────────────────────────────────────────


class TestCardStructure:
    """Tests for the build_report_card() method."""

    def test_card_has_config_and_header(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        assert card is not None
        assert card["config"]["wide_screen_mode"] is True
        assert "header" in card
        assert "elements" in card

    def test_card_header_contains_short_id(self):
        sender = FeishuSender(make_config())
        data = make_report_data(account_id="8884033849")
        card = sender.build_report_card(data)
        assert "033849" in card["header"]["title"]["content"]

    def test_positive_day_uses_green_header(self):
        sender = FeishuSender(make_config())
        data = make_report_data(
            current_asset=make_daily_summary(total=1010000.0),
            previous_asset=make_daily_summary(total=1000000.0),
        )
        card = sender.build_report_card(data)
        assert card["header"]["template"] == "green"

    def test_negative_day_uses_red_header(self):
        sender = FeishuSender(make_config())
        data = make_report_data(
            current_asset=make_daily_summary(total=990000.0),
            previous_asset=make_daily_summary(total=1000000.0),
        )
        card = sender.build_report_card(data)
        assert card["header"]["template"] == "red"

    def test_zero_change_uses_blue_header(self):
        sender = FeishuSender(make_config())
        data = make_report_data(
            previous_asset=make_daily_summary(total=1000000.0),
        )
        card = sender.build_report_card(data)
        assert card["header"]["template"] == "blue"

    def test_no_previous_day_uses_blue_header(self):
        """First collection day (no previous data) should use neutral blue."""
        sender = FeishuSender(make_config())
        data = make_report_data(previous_asset=None)
        card = sender.build_report_card(data)
        assert card["header"]["template"] == "blue"

    def test_card_includes_overview_markdown(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        first = card["elements"][0]
        assert first["tag"] == "markdown"
        assert "总资产" in first["content"]
        assert "¥1,000,000.00" in first["content"]

    def test_card_includes_footer_note(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        last = card["elements"][-1]
        assert last["tag"] == "note"
        assert "quant-panel" in last["elements"][0]["content"]


# ── Tests: Chart image ────────────────────────────────────────────────────


class TestChartImage:
    """Tests for chart image embedding."""

    def test_chart_image_embedded_when_key_provided(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data, chart_img_key="img_v2_test123")
        img_elements = [e for e in card["elements"] if e["tag"] == "img"]
        assert len(img_elements) == 1
        assert img_elements[0]["img_key"] == "img_v2_test123"

    def test_no_chart_when_key_none(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data, chart_img_key=None)
        img_elements = [e for e in card["elements"] if e["tag"] == "img"]
        assert len(img_elements) == 0

    def test_no_chart_when_disabled_in_config(self):
        sender = FeishuSender(make_config(chart_enabled=False))
        data = make_report_data()
        card = sender.build_report_card(data, chart_img_key="img_v2_test123")
        img_elements = [e for e in card["elements"] if e["tag"] == "img"]
        assert len(img_elements) == 0


# ── Tests: Positions table ────────────────────────────────────────────────


class TestPositionsTable:
    """Tests for the positions markdown table."""

    def test_positions_table_present_with_data(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**📈 持仓" in e["content"]
        ]
        assert len(md_contents) == 1
        assert "贵州茅台" in md_contents[0]
        assert "五粮液" in md_contents[0]

    def test_positions_table_omitted_when_empty(self):
        sender = FeishuSender(make_config())
        data = make_report_data(positions=[])
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**📈 持仓" in e["content"]
        ]
        assert len(md_contents) == 0

    def test_positions_table_has_gfm_pipe_syntax(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**📈 持仓" in e["content"]
        ]
        assert "| --- |" in md_contents[0]
        assert "600519.SH" in md_contents[0]

    def test_profit_loss_color_tags(self):
        """Profitable positions use green, losing positions use red."""
        sender = FeishuSender(make_config())
        data = make_report_data(positions=[
            make_position("600519.SH", "茅台", 100, 180000.0, 1700.0, 1800.0),  # profit
            make_position("000001.SZ", "平安", 500, 40000.0, 100.0, 80.0),      # loss
        ])
        card = sender.build_report_card(data)
        md = [e["content"] for e in card["elements"]
              if e["tag"] == "markdown" and "**📈 持仓" in e["content"]][0]
        assert "<font color='green'>" in md   # profit row
        assert "<font color='red'>" in md     # loss row


# ── Tests: Trades table ───────────────────────────────────────────────────


class TestTradesTable:
    """Tests for the trades markdown table."""

    def test_trades_table_present_with_data(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**🤖 今日成交" in e["content"]
        ]
        assert len(md_contents) == 1

    def test_trades_table_omitted_when_empty(self):
        sender = FeishuSender(make_config())
        data = make_report_data(trades=[])
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**🤖 今日成交" in e["content"]
        ]
        assert len(md_contents) == 0

    def test_buy_in_green_sell_in_red(self):
        sender = FeishuSender(make_config())
        data = make_report_data(trades=[
            make_trade("buy", 50000, 5.0),
            make_trade("sell", 30000, 8.0),
        ])
        card = sender.build_report_card(data)
        md = [e["content"] for e in card["elements"]
              if e["tag"] == "markdown" and "**🤖 今日成交" in e["content"]][0]
        assert "<font color='green'>买入</font>" in md
        assert "<font color='red'>卖出</font>" in md

    def test_trades_table_has_total_row(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        md = [e["content"] for e in card["elements"]
              if e["tag"] == "markdown" and "**🤖 今日成交" in e["content"]][0]
        assert "**合计**" in md


# ── Tests: Trading costs ──────────────────────────────────────────────────


class TestTradingCosts:
    """Tests for the trading costs markdown section."""

    def test_costs_present_when_trades_exist(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**💸 交易损耗" in e["content"]
        ]
        assert len(md_contents) == 1

    def test_costs_omitted_when_no_trades(self):
        sender = FeishuSender(make_config())
        data = make_report_data(trades=[])
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**💸 交易损耗" in e["content"]
        ]
        assert len(md_contents) == 0


# ── Tests: Commentary ─────────────────────────────────────────────────────


class TestCommentary:
    """Tests for the auto-generated commentary."""

    def test_positive_commentary(self):
        sender = FeishuSender(make_config())
        text = sender._generate_commentary_text(1000.0, 1.5)
        assert "喝了口汤" in text
        assert "+1.50%" in text

    def test_negative_commentary(self):
        sender = FeishuSender(make_config())
        text = sender._generate_commentary_text(-1000.0, -1.5)
        assert "回调" in text
        assert "-1.50%" in text

    def test_zero_commentary(self):
        sender = FeishuSender(make_config())
        text = sender._generate_commentary_text(0.0, 0.0)
        assert "波澜不惊" in text

    def test_card_includes_commentary(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        md_contents = [
            e["content"] for e in card["elements"]
            if e["tag"] == "markdown" and "**🗣️ 锐评" in e["content"]
        ]
        assert len(md_contents) == 1


# ── Tests: Card size ──────────────────────────────────────────────────────


class TestCardSize:
    """Tests for card size checking and truncation."""

    def test_normal_card_under_limit(self):
        sender = FeishuSender(make_config())
        data = make_report_data()
        card = sender.build_report_card(data)
        card_json = json.dumps(card, ensure_ascii=False)
        assert len(card_json.encode("utf-8")) < CARD_MAX_BYTES

    def test_many_positions_under_limit(self):
        """10 positions should still fit under the 30KB limit."""
        sender = FeishuSender(make_config())
        positions = [
            make_position(f"60000{i}.SH", f"股票{i}", 100 * i, 10000.0 * i, 10.0 * i, 12.0 * i)
            for i in range(10)
        ]
        data = make_report_data(positions=positions, trades=[])
        card = sender.build_report_card(data)
        card_json = json.dumps(card, ensure_ascii=False)
        assert len(card_json.encode("utf-8")) < CARD_MAX_BYTES

    def test_truncation_reduces_positions(self):
        """Truncation should reduce reported positions count."""
        sender = FeishuSender(make_config())
        # Create many positions to force truncation
        positions = [
            make_position(f"6000{i:02d}.SH", f"VeryLongStockName{i}", 100 * (i + 1),
                          50000.0, 100.0 + i, 120.0 + i)
            for i in range(20)
        ]
        data = make_report_data(positions=positions, trades=[
            make_trade("buy", 50000, 5.0) for _ in range(15)
        ])
        card = sender.build_report_card(data)
        card_json = json.dumps(card, ensure_ascii=False)
        assert len(card_json.encode("utf-8")) <= CARD_MAX_BYTES


# ── Tests: Markdown helpers ───────────────────────────────────────────────


class TestMarkdownHelpers:
    """Tests for the markdown table building helpers."""

    def test_positions_md_has_correct_columns(self):
        positions = [make_position()]
        md = FeishuSender._build_positions_md_table(positions)
        assert "名称/代码" in md
        assert "数量" in md
        assert "成本" in md
        assert "现价" in md
        assert "市值" in md
        assert "盈亏" in md
        assert "占比" in md

    def test_trades_md_has_correct_columns(self):
        trades = [make_trade()]
        md = FeishuSender._build_trades_md_table(trades)
        assert "名称/代码" in md
        assert "方向" in md
        assert "数量" in md
        assert "价格" in md
        assert "金额" in md
        assert "损耗" in md

    def test_costs_md_shows_daily_and_cumulative(self):
        data = make_report_data()
        md = FeishuSender._build_costs_md(data)
        assert "今日" in md
        assert "累计" in md
        assert "¥17.00" in md   # daily total_cost
        assert "¥170.00" in md  # cumulative total_cost

    def test_build_report_card_with_no_trades(self):
        """Card should be valid even with no trades and no previous day."""
        sender = FeishuSender(make_config())
        data = make_report_data(trades=[], previous_asset=None,
                                daily_trading_costs={"total_cost": 0},
                                cumulative_trading_costs={"total_cost": 0})
        card = sender.build_report_card(data)
        assert card is not None
        # Should still have overview and commentary
        assert any("总资产" in e.get("content", "") for e in card["elements"] if e["tag"] == "markdown")


# ── Tests: Token and send mocks ───────────────────────────────────────────


class TestSenderWithMocks:
    """Integration-style tests using mocked HTTP responses."""

    def test_send_report_success(self):
        """Verify send_report flow with mocked API calls."""
        sender = FeishuSender(make_config())

        token_resp = json.dumps({
            "code": 0,
            "tenant_access_token": "tok_test",
            "expire": 7200,
        }).encode()

        msg_resp = json.dumps({
            "code": 0,
            "data": {"message_id": "om_test123"},
        }).encode()

        data = make_report_data()

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value.read.side_effect = [
                token_resp,
                msg_resp,
            ]
            result = sender.send_report(data)
            assert result is True

    def test_send_report_with_chart(self):
        """Verify send_report flow with chart upload."""
        sender = FeishuSender(make_config())

        token_resp = json.dumps({
            "code": 0,
            "tenant_access_token": "tok_test",
            "expire": 7200,
        }).encode()

        img_resp = json.dumps({
            "code": 0,
            "data": {"image_key": "img_v2_test"},
        }).encode()

        msg_resp = json.dumps({
            "code": 0,
            "data": {"message_id": "om_test123"},
        }).encode()

        data = make_report_data()
        chart_png = b'\x89PNG\r\n\x1a\n'  # minimal PNG header

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value.read.side_effect = [
                token_resp,   # token
                img_resp,     # image upload
                msg_resp,     # message send
            ]
            result = sender.send_report(data, chart_png)
            assert result is True

    def test_send_report_chart_upload_fails_gracefully(self):
        """Card should still be sent even if chart upload fails."""
        sender = FeishuSender(make_config())

        token_resp = json.dumps({
            "code": 0,
            "tenant_access_token": "tok_test",
            "expire": 7200,
        }).encode()

        img_fail = json.dumps({
            "code": 1,
            "msg": "upload failed",
        }).encode()

        msg_resp = json.dumps({
            "code": 0,
            "data": {"message_id": "om_test123"},
        }).encode()

        data = make_report_data()
        chart_png = b'\x89PNG\r\n\x1a\n'

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value.read.side_effect = [
                token_resp,   # token
                img_fail,     # image upload FAILED
                msg_resp,     # message still sent (without chart)
            ]
            result = sender.send_report(data, chart_png)
            assert result is True

    def test_send_report_token_fails(self):
        """Should return False when token acquisition fails."""
        sender = FeishuSender(make_config())

        token_fail = json.dumps({
            "code": 1,
            "msg": "invalid app_id",
        }).encode()

        data = make_report_data()

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value.read.return_value = token_fail
            result = sender.send_report(data)
            assert result is False

    def test_test_connection_success(self):
        sender = FeishuSender(make_config())

        token_resp = json.dumps({
            "code": 0,
            "tenant_access_token": "tok_test",
            "expire": 7200,
        }).encode()

        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_urlopen.return_value.__enter__.return_value.read.return_value = token_resp
            assert sender.test_connection() is True
