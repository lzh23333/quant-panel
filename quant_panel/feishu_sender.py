"""Feishu/Lark bot integration for sending daily asset reports.

Uses Feishu OpenAPI (self-built app bot) to send interactive card messages
with embedded chart images, position tables, and trade summaries.

Zero extra dependencies — uses stdlib urllib for the three REST endpoints:
  - Tenant access token: POST /open-apis/auth/v3/tenant_access_token/internal
  - Image upload:        POST /open-apis/im/v1/images
  - Message send:        POST /open-apis/im/v1/messages
"""

import json
import logging
import time
from datetime import date
from typing import List, Optional
from urllib import request
from urllib.error import URLError

from quant_panel.config import FeishuConfig
from quant_panel.report import ReportData

logger = logging.getLogger(__name__)

# ── Feishu OpenAPI endpoints ──────────────────────────────────────────────
FEISHU_TOKEN_URL = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
FEISHU_IMAGE_URL = "https://open.feishu.cn/open-apis/im/v1/images"
FEISHU_MESSAGE_URL = "https://open.feishu.cn/open-apis/im/v1/messages"

# Card size limit for OpenAPI interactive messages (bytes)
CARD_MAX_BYTES = 30 * 1024  # 30 KB


class FeishuSender:
    """Send daily asset reports via Feishu self-built app bot.

    Uses interactive cards (Schema 2.0) with markdown sections for text,
    native image embedding for the asset trend chart, and GFM pipe tables
    for positions and trades.

    Usage::

        sender = FeishuSender(config.feishu)
        sender.send_report(report_data, chart_png_bytes)
    """

    # Card header colour per daily-change sentiment
    HEADER_TEMPLATES = {
        "positive": "green",
        "negative": "red",
        "neutral": "blue",
    }

    def __init__(self, config: FeishuConfig):
        """Initialise sender with Feishu configuration.

        Args:
            config: FeishuConfig from the application config.

        Raises:
            ValueError: If app_id or app_secret is missing.
        """
        if config is None:
            raise ValueError("FeishuConfig cannot be None")
        if not config.app_id or not config.app_secret:
            raise ValueError(
                "Feishu app_id and app_secret are required for the self-built app bot. "
                "Set them in config.yaml under the 'feishu:' section."
            )

        self.config = config
        self._access_token: Optional[str] = None
        self._token_expires_at: float = 0.0

        logger.info(
            "FeishuSender initialised: recipients=%d, chart_enabled=%s, chart_days=%d",
            len(config.receive_ids),
            config.chart_enabled,
            config.chart_days,
        )

    # ── Token management ──────────────────────────────────────────────────

    def _get_access_token(self) -> Optional[str]:
        """Obtain or refresh the tenant access token.

        Tokens expire after ~2 hours.  This method caches the token and
        refreshes it with a 5-minute buffer before expiry.

        Returns:
            Access token string, or ``None`` on failure.
        """
        # Refresh if expired (with 5-minute / 300 s buffer)
        if self._access_token and time.time() < self._token_expires_at - 300:
            return self._access_token

        body = json.dumps({
            "app_id": self.config.app_id,
            "app_secret": self.config.app_secret,
        }).encode("utf-8")

        req = request.Request(
            FEISHU_TOKEN_URL,
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
        )

        try:
            with request.urlopen(req, timeout=10) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except (URLError, OSError) as exc:
            logger.error("Failed to get Feishu access token: %s", exc)
            return None

        if result.get("code") != 0:
            logger.error(
                "Feishu token error: code=%s, msg=%s",
                result.get("code"),
                result.get("msg"),
            )
            return None

        self._access_token = result["tenant_access_token"]
        self._token_expires_at = time.time() + result.get("expire", 7200)
        logger.info("Feishu access token refreshed (expires in %ds)", result.get("expire", 7200))
        return self._access_token

    # ── Image upload ──────────────────────────────────────────────────────

    def _upload_image(self, image_bytes: bytes) -> Optional[str]:
        """Upload a PNG image to Feishu and return its ``image_key``.

        Args:
            image_bytes: Raw PNG bytes (e.g. from matplotlib).

        Returns:
            Image key string like ``"img_v2_abc123"``, or ``None`` on failure.
        """
        token = self._get_access_token()
        if not token:
            return None

        # Build multipart/form-data body manually (no extra deps)
        boundary = f"----FormBoundary{int(time.time() * 1000)}"
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="image_type"\r\n\r\n'
            f"message\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="image"; filename="chart.png"\r\n'
            f"Content-Type: image/png\r\n\r\n"
        ).encode("utf-8") + image_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

        req = request.Request(
            FEISHU_IMAGE_URL,
            data=body,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
        )

        try:
            with request.urlopen(req, timeout=15) as resp:
                result = json.loads(resp.read().decode("utf-8"))
        except (URLError, OSError) as exc:
            logger.error("Image upload failed: %s", exc)
            return None

        if result.get("code") != 0:
            logger.error("Image upload error: code=%s, msg=%s", result.get("code"), result.get("msg"))
            return None

        image_key = result["data"]["image_key"]
        logger.info("Image uploaded: %s", image_key)
        return image_key

    # ── Card builder ──────────────────────────────────────────────────────

    def build_report_card(
        self,
        data: ReportData,
        chart_img_key: Optional[str] = None,
    ) -> Optional[dict]:
        """Build a Feishu interactive card (Schema 2.0) from report data.

        Args:
            data: Full report data (asset, positions, trades, costs).
            chart_img_key: Pre-uploaded Feishu image key, or ``None`` to omit
                the chart section.

        Returns:
            Feishu card JSON dict, or ``None`` if construction fails.
        """
        # ── Derived values ────────────────────────────────────────────
        daily_change = 0.0
        daily_change_pct = 0.0
        if data.previous_asset:
            daily_change = data.current_asset.total_asset - data.previous_asset.total_asset
            if data.previous_asset.total_asset > 0:
                daily_change_pct = daily_change / data.previous_asset.total_asset * 100

        is_positive = daily_change >= 0
        color = "green" if is_positive else "red"
        sign = "+" if is_positive else ""
        arrow = "\U0001F4C8" if is_positive else "\U0001F4C9"  # 📈 / 📉

        short_id = str(data.account_id)[-6:]

        # ── Build element list ───────────────────────────────────────
        elements: list = []

        # 1. Asset overview
        elements.append({
            "tag": "markdown",
            "content": (
                f"**总资产：¥{data.current_asset.total_asset:,.2f}**\n"
                f"日变动：<font color='{color}'>{sign}¥{daily_change:,.2f} "
                f"({sign}{daily_change_pct:.2f}%) {arrow}</font>\n\n"
                f"持仓市值：¥{data.current_asset.market_value:,.2f}"
                f"　|　可用资金：¥{data.current_asset.cash:,.2f}"
                f"　|　持仓 {len(data.positions)} 只"
            ),
        })
        elements.append({"tag": "hr"})

        # 2. Chart image (if available)
        if chart_img_key and self.config.chart_enabled:
            elements.append({
                "tag": "img",
                "img_key": chart_img_key,
                "alt": {"tag": "plain_text", "content": "资产趋势图"},
                "mode": "fit_horizontal",
            })
            elements.append({"tag": "hr"})

        # 3. Positions table (top 10)
        positions = data.positions[:10]
        if positions:
            elements.append({
                "tag": "markdown",
                "content": self._build_positions_md_table(positions),
            })
            elements.append({"tag": "hr"})

        # 4. Trades table
        trades = data.trades or []
        if trades:
            elements.append({
                "tag": "markdown",
                "content": self._build_trades_md_table(trades),
            })

            # 5. Trading costs (only when there were trades)
            elements.append({
                "tag": "markdown",
                "content": self._build_costs_md(data),
            })
            elements.append({"tag": "hr"})

        # 6. Commentary
        commentary = self._generate_commentary_text(daily_change, daily_change_pct)
        elements.append({
            "tag": "markdown",
            "content": f"**🗣️ 锐评**\n{commentary}",
        })
        elements.append({"tag": "hr"})

        # 7. Footer note
        elements.append({
            "tag": "note",
            "elements": [
                {"tag": "plain_text", "content": f"quant-panel | {data.report_date} | 自动生成"},
            ],
        })

        # ── Assemble card ────────────────────────────────────────────
        header_template = self.HEADER_TEMPLATES[
            "positive" if daily_change > 0 else "negative" if daily_change < 0 else "neutral"
        ]

        card = {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": f"📊 资产日报 - {short_id}"},
                "template": header_template,
            },
            "elements": elements,
        }

        # ── Size check & truncate if needed ──────────────────────────
        card_json = json.dumps(card, ensure_ascii=False)
        if len(card_json.encode("utf-8")) > CARD_MAX_BYTES:
            logger.warning(
                "Card size %d exceeds limit %d, truncating",
                len(card_json.encode("utf-8")),
                CARD_MAX_BYTES,
            )
            return self._truncate_card(card, positions, trades, CARD_MAX_BYTES)

        return card

    # ── Markdown table builders ───────────────────────────────────────────

    @staticmethod
    def _build_positions_md_table(positions) -> str:
        """Build a GFM pipe table for the top positions."""
        total_value = sum(p.market_value for p in positions)
        lines = [
            "**📈 持仓 Top 10**",
            "",
            "| 名称/代码 | 数量 | 成本 | 现价 | 市值 | 盈亏 | 占比 |",
            "| --- | --- | --- | --- | --- | --- | --- |",
        ]
        for pos in positions:
            pct = (pos.market_value / total_value * 100) if total_value > 0 else 0
            if pos.cost_price > 0:
                profit = (pos.current_price - pos.cost_price) * pos.volume
                profit_pct = (pos.current_price - pos.cost_price) / pos.cost_price * 100
                c = "green" if profit >= 0 else "red"
                s = "+" if profit >= 0 else ""
                profit_str = f"<font color='{c}'>{s}{profit:,.0f}({s}{profit_pct:.1f}%)</font>"
                cost_str = f"{pos.cost_price:.2f}"
            else:
                profit_str = "-"
                cost_str = "-"
            cur_str = f"{pos.current_price:.2f}" if pos.current_price > 0 else "-"
            lines.append(
                f"| {pos.stock_name}/{pos.stock_code} | {pos.volume:,} | {cost_str} | "
                f"{cur_str} | {pos.market_value:,.0f} | {profit_str} | {pct:.1f}% |"
            )
        return "\n".join(lines)

    @staticmethod
    def _build_trades_md_table(trades: List[dict]) -> str:
        """Build a GFM pipe table for today's trades."""
        total_cost = sum(t.get("total_cost", 0) for t in trades)
        lines = [
            "**🤖 今日成交**",
            "",
            "| 名称/代码 | 方向 | 数量 | 价格 | 金额 | 损耗 |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        for trade in trades:
            direction = trade.get("direction", "buy")
            d = "买入" if direction == "buy" else "卖出"
            c = "green" if direction == "buy" else "red"
            lines.append(
                f"| {trade.get('stock_name','-')}/{trade.get('stock_code','-')} | "
                f"<font color='{c}'>{d}</font> | "
                f"{trade.get('volume',0):,} | "
                f"{trade.get('price',0):.2f} | "
                f"{trade.get('amount',0):,.0f} | "
                f"{trade.get('total_cost',0):.2f} |"
            )
        lines.append(f"| **合计** | | | | | **{total_cost:.2f}** |")
        return "\n".join(lines)

    @staticmethod
    def _build_costs_md(data: ReportData) -> str:
        """Build markdown for the trading cost summary."""
        d = data.daily_trading_costs or {}
        c = data.cumulative_trading_costs or {}
        return (
            "**💸 交易损耗**\n"
            f"今日：¥{d.get('total_cost', 0):,.2f} "
            f"(佣{d.get('commission', 0):.2f}"
            f" + 印{d.get('stamp_duty', 0):.2f}"
            f" + 过{d.get('transfer_fee', 0):.2f})\n"
            f"累计：¥{c.get('total_cost', 0):,.2f} "
            f"(佣{c.get('total_commission', 0):.2f}"
            f" + 印{c.get('total_stamp_duty', 0):.2f}"
            f" + 过{c.get('total_transfer_fee', 0):.2f})"
        )

    # ── Commentary ────────────────────────────────────────────────────────

    @staticmethod
    def _generate_commentary_text(daily_change: float, daily_change_pct: float) -> str:
        """Generate a short Chinese commentary based on daily performance."""
        if daily_change > 0:
            return f"今天跟着大盘喝了口汤，+{daily_change_pct:.2f}% 的收益中规中矩。持仓表现尚可，继续保持。"
        elif daily_change < 0:
            return f"今天市场回调，{daily_change_pct:.2f}% 的跌幅在接受范围内。别慌，长期投资看的是大趋势。"
        else:
            return "今天波澜不惊，资产没有变化。有时候不操作就是最好的操作。"

    # ── Card truncation ───────────────────────────────────────────────────

    def _truncate_card(
        self,
        card: dict,
        positions,
        trades: list,
        max_bytes: int,
    ) -> dict:
        """Reduce card size by capping table rows until it fits."""
        # Try reducing positions to 5, then to 3
        for pos_limit in (5, 3):
            reduced: list = []
            for el in card.get("elements", []):
                content = el.get("content", "")
                if isinstance(content, str) and "**📈 持仓" in content:
                    reduced.append({
                        "tag": "markdown",
                        "content": self._build_positions_md_table(positions[:pos_limit]),
                    })
                else:
                    reduced.append(el)
            test_card = {**card, "elements": reduced}
            if len(json.dumps(test_card, ensure_ascii=False).encode("utf-8")) <= max_bytes:
                logger.info("Card truncated to %d positions", pos_limit)
                return test_card

        # Last resort: drop chart image and trades
        stripped = [
            el for el in card.get("elements", [])
            if el.get("tag") != "img"
            and "**🤖 今日成交" not in el.get("content", "")
        ]
        logger.warning("Card severely truncated (chart + trades removed)")
        return {**card, "elements": stripped}

    # ── Sending ───────────────────────────────────────────────────────────

    def send_report(
        self,
        data: ReportData,
        chart_png: Optional[bytes] = None,
    ) -> bool:
        """Orchestrate the full send: build card, upload chart, deliver.

        Args:
            data: ReportData to send.
            chart_png: Raw PNG bytes of the asset chart (optional).

        Returns:
            ``True`` if at least one recipient received the message.
        """
        # Upload chart image (non-fatal on failure)
        chart_img_key: Optional[str] = None
        if chart_png and self.config.chart_enabled:
            chart_img_key = self._upload_image(chart_png)
            if not chart_img_key:
                logger.warning("Chart upload failed — card will be sent without chart")

        # Build card
        card = self.build_report_card(data, chart_img_key)
        if card is None:
            logger.error("Failed to build Feishu card")
            return False

        # Send to all recipients
        return self._send_to_recipients(card)

    def _send_to_recipients(self, card: dict) -> bool:
        """Send a card message to all configured recipients via OpenAPI.

        Returns:
            ``True`` if at least one send succeeded.
        """
        token = self._get_access_token()
        if not token:
            return False

        content = json.dumps(card, ensure_ascii=False)
        success_count = 0

        for receive_id in self.config.receive_ids:
            body = json.dumps({
                "receive_id": receive_id,
                "msg_type": "interactive",
                "content": content,
            }, ensure_ascii=False).encode("utf-8")

            url = f"{FEISHU_MESSAGE_URL}?receive_id_type={self.config.receive_id_type}"
            req = request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "Authorization": f"Bearer {token}",
                },
            )

            try:
                with request.urlopen(req, timeout=10) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                if result.get("code") == 0:
                    msg_id = result.get("data", {}).get("message_id", "?")
                    logger.info("Sent to %s: message_id=%s", receive_id, msg_id)
                    success_count += 1
                else:
                    logger.error(
                        "Send to %s failed: code=%s msg=%s",
                        receive_id,
                        result.get("code"),
                        result.get("msg"),
                    )
            except (URLError, OSError) as exc:
                logger.error("Send to %s failed (network): %s", receive_id, exc)

        return success_count > 0

    # ── Connection test ───────────────────────────────────────────────────

    def test_connection(self) -> bool:
        """Test Feishu API connectivity by requesting an access token.

        Returns:
            ``True`` if the token was obtained successfully.
        """
        token = self._get_access_token()
        if token:
            logger.info("Feishu connection test: OK")
            return True
        logger.error("Feishu connection test: FAILED")
        return False
