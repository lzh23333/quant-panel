"""Trading cost calculation module.

Provides functions to calculate commission, stamp duty, and transfer fees
for A-share trading on Shanghai Stock Exchange.
"""

from dataclasses import dataclass
from typing import Literal


@dataclass
class TradingCosts:
    """Trading cost breakdown."""

    amount: float  # Trading amount
    commission: float  # Commission fee
    stamp_duty: float  # Stamp duty (only on sell)
    transfer_fee: float  # Transfer fee
    total_cost: float  # Total cost
    cost_rate: float  # Cost rate (total_cost / amount)


def calculate_trading_costs(
    amount: float,
    direction: Literal["buy", "sell"],
    commission_rate: float = 0.0003,
    min_commission: float = 5.0,
    stamp_duty_rate: float = 0.0005,
    transfer_fee_rate: float = 0.00001,
) -> TradingCosts:
    """Calculate A-share trading costs.

    A-share trading rules:
    1. Commission: charged on both buy and sell, typically 0.03%, minimum 5 yuan
    2. Stamp duty: charged only on sell, 0.05%
    3. Transfer fee: charged on both buy and sell, 0.001%

    Args:
        amount: Trading amount in yuan
        direction: Trading direction, "buy" or "sell"
        commission_rate: Commission rate, default 0.0003 (0.03%)
        min_commission: Minimum commission, default 5 yuan
        stamp_duty_rate: Stamp duty rate, default 0.0005 (0.05%, sell only)
        transfer_fee_rate: Transfer fee rate, default 0.00001 (0.001%)

    Returns:
        TradingCosts object with fee breakdown
    """

    # 1. Calculate commission (both directions)
    commission = max(amount * commission_rate, min_commission)

    # 2. Calculate stamp duty (only on sell)
    stamp_duty = amount * stamp_duty_rate if direction == "sell" else 0.0

    # 3. Calculate transfer fee (both directions)
    transfer_fee = amount * transfer_fee_rate

    # 4. Round to cents (minimum unit 0.01 yuan)
    commission = round(commission, 2)
    stamp_duty = round(stamp_duty, 2)
    transfer_fee = round(transfer_fee, 2)

    # 5. Calculate total cost
    total_cost = commission + stamp_duty + transfer_fee

    # 6. Calculate cost rate
    cost_rate = total_cost / amount if amount > 0 else 0.0

    return TradingCosts(
        amount=amount,
        commission=commission,
        stamp_duty=stamp_duty,
        transfer_fee=transfer_fee,
        total_cost=total_cost,
        cost_rate=cost_rate,
    )