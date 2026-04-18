"""Database module for SQLite operations.

This module provides database initialization and CRUD operations
for daily asset snapshots and position data.
"""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import List, Optional


@dataclass
class DailySummary:
    """Daily asset summary record."""

    date: date
    account_id: str
    total_asset: float
    cash: float
    market_value: float


@dataclass
class PositionSnapshot:
    """Position snapshot record."""

    date: date
    account_id: str
    stock_code: str
    stock_name: str
    volume: int
    market_value: float
    cost_price: float = 0.0
    current_price: float = 0.0


class Database:
    """SQLite database manager."""

    def __init__(self, db_path: str = "data/quant_panel.db"):
        """Initialize database connection.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_tables()

    @contextmanager
    def _get_connection(self):
        """Get database connection context manager."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_tables(self) -> None:
        """Initialize database tables."""
        with self._get_connection() as conn:
            # Daily asset summary table
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_summary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE NOT NULL,
                    account_id TEXT NOT NULL,
                    total_asset REAL NOT NULL,
                    cash REAL NOT NULL,
                    market_value REAL NOT NULL,
                    UNIQUE(date, account_id)
                )
                """
            )

            # Position snapshot table
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS position_snapshot (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE NOT NULL,
                    account_id TEXT NOT NULL,
                    stock_code TEXT NOT NULL,
                    stock_name TEXT NOT NULL,
                    volume INTEGER NOT NULL,
                    market_value REAL NOT NULL,
                    UNIQUE(date, account_id, stock_code)
                )
                """
            )

            # Trade record table (daily transactions)
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trade_record (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    record_date DATE NOT NULL,
                    account_id TEXT NOT NULL,
                    stock_code TEXT NOT NULL,
                    stock_name TEXT NOT NULL,
                    order_id INTEGER,
                    order_sysid TEXT,
                    traded_time TEXT,
                    direction INTEGER NOT NULL,
                    volume INTEGER NOT NULL,
                    price REAL NOT NULL,
                    amount REAL NOT NULL
                )
                """
            )

            # Run migrations for existing databases
            self._migrate_tables(conn)

            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trade_record_date ON trade_record(record_date)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_trade_record_account ON trade_record(account_id)"
            )

            # Create indexes for faster queries
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_summary_date ON daily_summary(date)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_summary_account ON daily_summary(account_id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_position_date ON position_snapshot(date)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_position_account ON position_snapshot(account_id)"
            )

    def _migrate_tables(self, conn) -> None:
        """Migrate existing tables to new schema."""
        cursor = conn.execute("PRAGMA table_info(trade_record)")
        columns = {row[1] for row in cursor.fetchall()}

        # Migrate old 'date' column to 'record_date'
        if 'date' in columns and 'record_date' not in columns:
            print("Migrating trade_record: date -> record_date")
            conn.execute("""
                ALTER TABLE trade_record RENAME COLUMN date TO record_date
            """)

        # Add new columns if they don't exist
        if 'order_id' not in columns:
            print("Adding order_id column to trade_record")
            conn.execute("ALTER TABLE trade_record ADD COLUMN order_id INTEGER")

        if 'order_sysid' not in columns:
            print("Adding order_sysid column to trade_record")
            conn.execute("ALTER TABLE trade_record ADD COLUMN order_sysid TEXT")

        # Add trading cost columns to trade_record
        for col in ['commission', 'stamp_duty', 'transfer_fee', 'total_cost']:
            if col not in columns:
                print(f"Adding {col} column to trade_record")
                conn.execute(f"ALTER TABLE trade_record ADD COLUMN {col} REAL DEFAULT 0.0")

        # Remove old sysid column if it exists
        if 'sysid' in columns:
            print("Removing deprecated sysid column from trade_record")
            # SQLite doesn't support DROP COLUMN directly, need to recreate table
            # For simplicity, we'll leave it for now as it won't cause issues

        # Add cost_price and current_price columns to position_snapshot
        cursor = conn.execute("PRAGMA table_info(position_snapshot)")
        pos_columns = {row[1] for row in cursor.fetchall()}

        if 'cost_price' not in pos_columns:
            print("Adding cost_price column to position_snapshot")
            conn.execute("ALTER TABLE position_snapshot ADD COLUMN cost_price REAL DEFAULT 0.0")

        if 'current_price' not in pos_columns:
            print("Adding current_price column to position_snapshot")
            conn.execute("ALTER TABLE position_snapshot ADD COLUMN current_price REAL DEFAULT 0.0")

    def save_daily_summary(
        self,
        record_date: date,
        account_id: str,
        total_asset: float,
        cash: float,
        market_value: float,
    ) -> bool:
        """Save or update daily asset summary.

        Args:
            record_date: Date of the record
            account_id: Account identifier
            total_asset: Total asset value
            cash: Available cash
            market_value: Total market value of positions

        Returns:
            True if successful
        """
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO daily_summary (date, account_id, total_asset, cash, market_value)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(date, account_id) DO UPDATE SET
                    total_asset = excluded.total_asset,
                    cash = excluded.cash,
                    market_value = excluded.market_value
                """,
                (record_date, account_id, total_asset, cash, market_value),
            )
        return True

    def save_position_snapshot(
        self,
        record_date: date,
        account_id: str,
        stock_code: str,
        stock_name: str,
        volume: int,
        market_value: float,
        cost_price: float = 0.0,
        current_price: float = 0.0,
    ) -> bool:
        """Save or update position snapshot.

        Args:
            record_date: Date of the record
            account_id: Account identifier
            stock_code: Stock code (e.g., "510300.SH")
            stock_name: Stock name
            volume: Position volume
            market_value: Market value of position
            cost_price: Cost price per share
            current_price: Current price per share

        Returns:
            True if successful
        """
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO position_snapshot
                (date, account_id, stock_code, stock_name, volume, market_value, cost_price, current_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date, account_id, stock_code) DO UPDATE SET
                    stock_name = excluded.stock_name,
                    volume = excluded.volume,
                    market_value = excluded.market_value,
                    cost_price = excluded.cost_price,
                    current_price = excluded.current_price
                """,
                (record_date, account_id, stock_code, stock_name, volume, market_value, cost_price, current_price),
            )
        return True

    def get_daily_summary(
        self,
        account_id: str,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[DailySummary]:
        """Get daily summary records for an account.

        Args:
            account_id: Account identifier
            start_date: Start date (inclusive), defaults to 30 days ago
            end_date: End date (inclusive), defaults to today

        Returns:
            List of daily summary records
        """
        if end_date is None:
            end_date = date.today()
        if start_date is None:
            from datetime import timedelta
            start_date = end_date - timedelta(days=30)

        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT date, account_id, total_asset, cash, market_value
                FROM daily_summary
                WHERE account_id = ? AND date BETWEEN ? AND ?
                ORDER BY date ASC
                """,
                (account_id, start_date, end_date),
            )
            rows = cursor.fetchall()

        return [
            DailySummary(
                date=date.fromisoformat(row["date"]),
                account_id=row["account_id"],
                total_asset=row["total_asset"],
                cash=row["cash"],
                market_value=row["market_value"],
            )
            for row in rows
        ]

    def get_latest_summary(self, account_id: str) -> Optional[DailySummary]:
        """Get the most recent daily summary for an account.

        Args:
            account_id: Account identifier

        Returns:
            Latest daily summary or None if no data
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT date, account_id, total_asset, cash, market_value
                FROM daily_summary
                WHERE account_id = ?
                ORDER BY date DESC
                LIMIT 1
                """,
                (account_id,),
            )
            row = cursor.fetchone()

        if row is None:
            return None

        return DailySummary(
            date=date.fromisoformat(row["date"]),
            account_id=row["account_id"],
            total_asset=row["total_asset"],
            cash=row["cash"],
            market_value=row["market_value"],
        )

    def get_position_snapshots(
        self,
        account_id: str,
        record_date: date,
    ) -> List[PositionSnapshot]:
        """Get position snapshots for an account on a specific date.

        Args:
            account_id: Account identifier
            record_date: Date to query

        Returns:
            List of position snapshots
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT date, account_id, stock_code, stock_name, volume, market_value, cost_price, current_price
                FROM position_snapshot
                WHERE account_id = ? AND date = ?
                ORDER BY market_value DESC
                """,
                (account_id, record_date),
            )
            rows = cursor.fetchall()

        return [
            PositionSnapshot(
                date=date.fromisoformat(row["date"]),
                account_id=row["account_id"],
                stock_code=row["stock_code"],
                stock_name=row["stock_name"],
                volume=row["volume"],
                market_value=row["market_value"],
                cost_price=row["cost_price"] if "cost_price" in row.keys() else 0.0,
                current_price=row["current_price"] if "current_price" in row.keys() else 0.0,
            )
            for row in rows
        ]

    def get_available_dates(self, account_id: str) -> List[date]:
        """Get all dates with recorded data for an account.

        Args:
            account_id: Account identifier

        Returns:
            List of dates
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT DISTINCT date FROM daily_summary
                WHERE account_id = ?
                ORDER BY date ASC
                """,
                (account_id,),
            )
            rows = cursor.fetchall()

        return [date.fromisoformat(row["date"]) for row in rows]

    def save_trade_record(
        self,
        record_date: date,
        account_id: str,
        stock_code: str,
        stock_name: str,
        order_id: Optional[int] = None,
        order_sysid: Optional[str] = None,
        traded_time: str = "",
        direction: int = 0,
        volume: int = 0,
        price: float = 0.0,
        amount: float = 0.0,
        commission: float = 0.0,
        stamp_duty: float = 0.0,
        transfer_fee: float = 0.0,
        total_cost: float = 0.0,
    ) -> bool:
        """Save a trade record.

        Args:
            record_date: Date of the record
            account_id: Account identifier
            stock_code: Stock code
            stock_name: Stock name
            order_id: Order ID
            order_sysid: System order ID
            traded_time: Trade time (HH:MM:SS)
            direction: 0 for buy, 1 for sell
            volume: Trade volume
            price: Trade price
            amount: Trade amount
            commission: Commission fee
            stamp_duty: Stamp duty
            transfer_fee: Transfer fee
            total_cost: Total trading cost

        Returns:
            True if successful
        """
        with self._get_connection() as conn:
            conn.execute(
                """
                INSERT INTO trade_record
                (record_date, account_id, stock_code, stock_name, order_id, order_sysid, traded_time, direction, volume, price, amount, commission, stamp_duty, transfer_fee, total_cost)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (record_date, account_id, stock_code, stock_name, order_id, order_sysid, traded_time, direction, volume, price, amount, commission, stamp_duty, transfer_fee, total_cost),
            )
        return True

    def get_trade_records(
        self,
        account_id: str,
        record_date: date,
    ) -> List[dict]:
        """Get trade records for an account on a specific date.

        Args:
            account_id: Account identifier
            record_date: Date to query

        Returns:
            List of trade records as dictionaries
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT record_date, account_id, stock_code, stock_name, order_id, order_sysid, traded_time, direction, volume, price, amount, commission, stamp_duty, transfer_fee, total_cost
                FROM trade_record
                WHERE account_id = ? AND record_date = ?
                ORDER BY traded_time ASC
                """,
                (account_id, record_date),
            )
            rows = cursor.fetchall()

        return [
            {
                "record_date": date.fromisoformat(row["record_date"]),
                "account_id": row["account_id"],
                "stock_code": row["stock_code"],
                "stock_name": row["stock_name"],
                "order_id": row["order_id"],
                "order_sysid": row["order_sysid"],
                "traded_time": row["traded_time"],
                "direction": "buy" if row["direction"] == 0 else "sell",
                "volume": row["volume"],
                "price": row["price"],
                "amount": row["amount"],
                "commission": row["commission"] if "commission" in row.keys() else 0.0,
                "stamp_duty": row["stamp_duty"] if "stamp_duty" in row.keys() else 0.0,
                "transfer_fee": row["transfer_fee"] if "transfer_fee" in row.keys() else 0.0,
                "total_cost": row["total_cost"] if "total_cost" in row.keys() else 0.0,
            }
            for row in rows
        ]

    def get_daily_trading_costs(
        self,
        account_id: str,
        record_date: date,
    ) -> dict:
        """Get trading costs for an account on a specific date.

        Args:
            account_id: Account identifier
            record_date: Date to query

        Returns:
            dict with commission, stamp_duty, transfer_fee, total_cost
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT
                    COALESCE(SUM(commission), 0.0) as commission,
                    COALESCE(SUM(stamp_duty), 0.0) as stamp_duty,
                    COALESCE(SUM(transfer_fee), 0.0) as transfer_fee,
                    COALESCE(SUM(total_cost), 0.0) as total_cost
                FROM trade_record
                WHERE account_id = ? AND record_date = ?
                """,
                (account_id, record_date),
            )
            row = cursor.fetchone()

        return {
            "commission": row["commission"],
            "stamp_duty": row["stamp_duty"],
            "transfer_fee": row["transfer_fee"],
            "total_cost": row["total_cost"],
        }

    def get_cumulative_trading_costs(
        self,
        account_id: str,
    ) -> dict:
        """Get cumulative trading costs for an account.

        Args:
            account_id: Account identifier

        Returns:
            dict with total_commission, total_stamp_duty, total_transfer_fee, total_cost
        """
        with self._get_connection() as conn:
            cursor = conn.execute(
                """
                SELECT
                    COALESCE(SUM(commission), 0.0) as total_commission,
                    COALESCE(SUM(stamp_duty), 0.0) as total_stamp_duty,
                    COALESCE(SUM(transfer_fee), 0.0) as total_transfer_fee,
                    COALESCE(SUM(total_cost), 0.0) as total_cost
                FROM trade_record
                WHERE account_id = ?
                """,
                (account_id,),
            )
            row = cursor.fetchone()

        return {
            "total_commission": row["total_commission"],
            "total_stamp_duty": row["total_stamp_duty"],
            "total_transfer_fee": row["total_transfer_fee"],
            "total_cost": row["total_cost"],
        }
