"""Configuration module for loading and validating settings.

Supports loading from YAML config file and environment variables.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml


@dataclass
class AccountConfig:
    """Account configuration."""

    id: str
    client_path: str


@dataclass
class EmailConfig:
    """Email configuration."""

    smtp_host: str = "smtp.qq.com"
    smtp_port: int = 465
    username: str = ""
    password: str = ""
    to: str = ""


@dataclass
class StorageConfig:
    """Storage configuration."""

    db_path: str = "data/quant_panel.db"


@dataclass
class ScheduleConfig:
    """Schedule configuration."""

    collect_time: str = "15:05"


@dataclass
class FeishuConfig:
    """Feishu/Lark bot configuration for sending reports via Feishu.

    Supports self-built app bot (app_id + app_secret) via OpenAPI.
    """

    app_id: str = ""
    app_secret: str = ""
    receive_id_type: str = "open_id"  # open_id | user_id | email | chat_id
    receive_ids: List[str] = field(default_factory=list)
    chart_enabled: bool = True
    chart_days: int = 60


@dataclass
class Config:
    """Application configuration."""

    accounts: List[AccountConfig]
    email: EmailConfig
    storage: StorageConfig
    schedule: ScheduleConfig
    feishu: Optional[FeishuConfig] = None

    @classmethod
    def from_yaml(cls, path: str = "config.yaml") -> "Config":
        """Load configuration from YAML file.

        Args:
            path: Path to YAML config file

        Returns:
            Config instance
        """
        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")

        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)

        return cls._from_dict(data)

    @classmethod
    def from_xtquant_config(
        cls, path: str = "H:/quant/something_for_nothing_etf/config.json"
    ) -> "Config":
        """Load configuration from xtquant config file.

        Args:
            path: Path to xtquant config.json

        Returns:
            Config instance with default values
        """
        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(f"xtquant config not found: {path}")

        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        accounts = [
            AccountConfig(
                id=str(acc["account_id"]),
                client_path=acc["client_path"],
            )
            for acc in data.get("accounts", [])
        ]

        return cls(
            accounts=accounts,
            email=EmailConfig(),
            storage=StorageConfig(),
            schedule=ScheduleConfig(),
        )

    @classmethod
    def _from_dict(cls, data: dict) -> "Config":
        """Create Config from dictionary."""
        accounts = [
            AccountConfig(id=str(acc["id"]), client_path=acc["client_path"])
            for acc in data.get("accounts", [])
        ]

        email_data = data.get("email", {})
        email = EmailConfig(
            smtp_host=email_data.get("smtp_host", "smtp.qq.com"),
            smtp_port=email_data.get("smtp_port", 465),
            username=email_data.get("username", ""),
            password=email_data.get("password", ""),
            to=email_data.get("to", ""),
        )

        storage_data = data.get("storage", {})
        storage = StorageConfig(db_path=storage_data.get("db_path", "data/quant_panel.db"))

        schedule_data = data.get("schedule", {})
        schedule = ScheduleConfig(collect_time=schedule_data.get("collect_time", "15:05"))

        # Feishu config (optional)
        feishu = None
        feishu_data = data.get("feishu")
        if feishu_data:
            feishu = FeishuConfig(
                app_id=feishu_data.get("app_id", ""),
                app_secret=feishu_data.get("app_secret", ""),
                receive_id_type=feishu_data.get("receive_id_type", "open_id"),
                receive_ids=feishu_data.get("receive_ids", []),
                chart_enabled=feishu_data.get("chart_enabled", True),
                chart_days=feishu_data.get("chart_days", 60),
            )

        return cls(
            accounts=accounts,
            email=email,
            storage=storage,
            schedule=schedule,
            feishu=feishu,
        )

    def get_account(self, account_id: str) -> Optional[AccountConfig]:
        """Get account configuration by ID.

        Args:
            account_id: Account identifier

        Returns:
            AccountConfig or None if not found
        """
        for acc in self.accounts:
            if acc.id == account_id:
                return acc
        return None
