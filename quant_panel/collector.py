"""Data collector module for querying xtquant.

This module provides read-only access to MiniQMT data.
Trading operations are strictly forbidden.
"""

import logging
import time
from dataclasses import dataclass
from datetime import date
from typing import List, Optional

from xtquant.xttrader import XtQuantTrader, XtQuantTraderCallback
from xtquant.xttype import StockAccount

logger = logging.getLogger(__name__)


@dataclass
class AssetData:
    """Asset data snapshot."""

    account_id: str
    total_asset: float
    cash: float
    market_value: float


@dataclass
class PositionData:
    """Position data snapshot."""

    account_id: str
    stock_code: str
    stock_name: str
    volume: int
    market_value: float
    cost_price: float = 0.0  # Cost price from XtPosition.avg_price
    current_price: float = 0.0  # Current price from xtdata.get_full_tick


class ReadOnlyCallback(XtQuantTraderCallback):
    """Empty callback for read-only client."""

    pass


class DataCollector:
    """Read-only data collector for MiniQMT.

    SAFETY: This class only performs query operations.
    Trading methods are not exposed.
    """

    # Forbidden methods that must never be called
    _FORBIDDEN_METHODS = {
        "order_stock",
        "order_stock_async",
        "cancel_order_stock",
        "cancel_order_stock_async",
        "cancel_order_stock_sysid",
        "cancel_order_stock_sysid_async",
        "fund_transfer",
    }

    def __init__(self, client_path: str, account_id: str):
        """Initialize data collector.

        Args:
            client_path: Path to MiniQMT userdata_mini directory
            account_id: Brokerage account ID
        """
        self.client_path = client_path
        # Keep original for query, try int for StockAccount
        self.account_id_str = str(account_id)
        try:
            self.account_id_int = int(account_id)
        except ValueError:
            self.account_id_int = account_id
        self.session_id = int(time.time())
        self._trader: Optional[XtQuantTrader] = None
        self._account: Optional[StockAccount] = None
        self._connected = False

        logger.info(f"Initialized DataCollector for account: {account_id}")

    def connect(self) -> bool:
        """Connect to MiniQMT.

        Returns:
            True if connected successfully

        Raises:
            ConnectionError: If connection fails
        """
        import random

        try:
            # Use random session_id to avoid conflicts
            self.session_id = random.randint(100000, 999999)
            self._trader = XtQuantTrader(self.client_path, self.session_id)
            self._account = StockAccount(self.account_id_str)

            logger.info(f"Connecting with session_id: {self.session_id}")

            # Register empty callback
            callback = ReadOnlyCallback()
            self._trader.register_callback(callback)

            # Start trader
            self._trader.start()
            time.sleep(0.5)  # Wait for trader to start

            # Connect
            result = self._trader.connect()
            if result != 0:
                raise ConnectionError(f"connect() returned error code: {result}")

            self._connected = True
            logger.info(f"Successfully connected to MiniQMT")
            return True

        except Exception as e:
            logger.error(f"Connection error: {e}")
            raise ConnectionError(f"Failed to connect: {e}") from e

    def disconnect(self) -> None:
        """Disconnect from MiniQMT."""
        if self._trader and self._connected:
            self._trader.stop()
            self._connected = False
            logger.info("Disconnected from MiniQMT")

    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()

    def _ensure_connected(self) -> None:
        """Ensure connection is active."""
        if not self._connected:
            raise ConnectionError("Not connected to MiniQMT")

    # ============ Safe Query Methods ============

    def query_asset(self) -> Optional[AssetData]:
        """Query account asset information.

        Returns:
            AssetData or None if query fails
        """
        self._ensure_connected()

        # Retry logic for query
        for attempt in range(3):
            try:
                result = self._trader.query_stock_asset(self._account)
                if result is not None and result.total_asset > 0:
                    return AssetData(
                        account_id=self.account_id_str,
                        total_asset=result.total_asset,
                        cash=result.cash,
                        market_value=result.market_value,
                    )
                # Wait before retry
                if attempt < 2:
                    logger.info(f"Query returned empty, retrying... ({attempt + 1}/3)")
                    time.sleep(1)
            except Exception as e:
                logger.error(f"Query attempt {attempt + 1} failed: {e}")
                if attempt < 2:
                    time.sleep(1)

        logger.error("All query attempts failed. Please ensure account is logged in MiniQMT.")
        return None

    def query_positions(self) -> List[PositionData]:
        """Query all stock positions with cost and current prices.

        Returns:
            List of PositionData with enhanced price information
        """
        self._ensure_connected()

        try:
            results = self._trader.query_stock_positions(self._account)
            if not results:
                return []

            # Batch get current prices using xtdata
            stock_codes = [pos.stock_code for pos in results]
            try:
                from xtquant import xtdata
                quotes = xtdata.get_full_tick(stock_codes) or {}
            except Exception as e:
                logger.warning(f"Failed to get tick data: {e}")
                quotes = {}

            positions = []
            for pos in results:
                # Get stock name from instrument_name if available
                stock_name = getattr(pos, "instrument_name", "")
                if not stock_name:
                    stock_name = pos.stock_code

                # Get cost price from avg_price
                cost_price = getattr(pos, "avg_price", 0.0)

                # Get current price from tick data
                current_price = 0.0
                if pos.stock_code in quotes:
                    tick_data = quotes[pos.stock_code]
                    if isinstance(tick_data, dict):
                        current_price = tick_data.get("lastPrice", 0.0)
                    elif hasattr(tick_data, "lastPrice"):
                        current_price = tick_data.lastPrice

                # Fallback: calculate current price from market_value / volume
                if current_price <= 0 and pos.volume > 0 and pos.market_value > 0:
                    current_price = pos.market_value / pos.volume

                positions.append(
                    PositionData(
                        account_id=self.account_id_str,
                        stock_code=pos.stock_code,
                        stock_name=stock_name,
                        volume=pos.volume,
                        market_value=pos.market_value,
                        cost_price=cost_price,
                        current_price=current_price,
                    )
                )

            return positions
        except Exception as e:
            logger.error(f"Failed to query positions: {e}")
            return []

    def query_trades(self) -> List[dict]:
        """Query today's trade records from orders.

        Returns:
            List of trade records as dictionaries
        """
        self._ensure_connected()

        try:
            # Query all orders (including filled and partially filled)
            results = self._trader.query_stock_orders(self._account, cancelable_only=False)
            if not results:
                return []

            trades = []
            for order in results:
                # Only include orders with traded volume (executed trades)
                if order.traded_volume > 0:
                    trades.append(
                        {
                            "account_id": self.account_id_str,
                            "stock_code": order.stock_code,
                            "order_id": order.order_id,
                            "order_sysid": order.order_sysid,
                            "traded_time": self._format_order_time(order.order_time),
                            "direction": "buy" if order.direction == 0 else "sell",
                            "volume": order.traded_volume,
                            "price": order.traded_price,
                            "amount": order.traded_price * order.traded_volume,
                            "order_status": order.order_status,
                        }
                    )

            return trades
        except Exception as e:
            logger.error(f"Failed to query trades: {e}")
            return []

    def _format_order_time(self, order_time: int) -> str:
        """Format order time from timestamp to string.

        Args:
            order_time: Order time as integer (YYYYMMDDHHMMSS format)

        Returns:
            Formatted time string (HH:MM:SS)
        """
        if not order_time:
            return ""
        time_str = str(order_time)
        if len(time_str) >= 6:
            return f"{time_str[-6:-4]}:{time_str[-4:-2]}:{time_str[-2:]}"
        return time_str

    def collect_daily_data(
        self, record_date: Optional[date] = None
    ) -> tuple[Optional[AssetData], List[PositionData]]:
        """Collect daily asset and position data.

        Args:
            record_date: Date for the record (defaults to today)

        Returns:
            Tuple of (AssetData, List[PositionData])
        """
        if record_date is None:
            record_date = date.today()

        logger.info(f"Collecting data for {self.account_id_str} on {record_date}")

        asset = self.query_asset()
        positions = self.query_positions()

        if asset:
            logger.info(
                f"Asset: total={asset.total_asset:.2f}, "
                f"cash={asset.cash:.2f}, market_value={asset.market_value:.2f}"
            )
        logger.info(f"Positions: {len(positions)} stocks")

        return asset, positions

    # ============ Security Interception ============

    def __getattr__(self, name: str):
        """Intercept access to forbidden trading methods.

        Raises:
            PermissionError: If the method is forbidden
            AttributeError: If the method doesn't exist
        """
        if name in self._FORBIDDEN_METHODS:
            logger.error(f"SECURITY: Blocked access to forbidden method: {name}")
            raise PermissionError(
                f"Method '{name}' is a trading operation and is STRICTLY FORBIDDEN. "
                "This system only allows query operations."
            )
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")
