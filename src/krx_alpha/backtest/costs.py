"""Adverse slippage and commission on each simulated fill."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Costs:
    commission_rate: Decimal = Decimal('0.00015')
    slippage_rate: Decimal = Decimal('0.0005')

    def __post_init__(self):
        if not all(Decimal(0) <= value < Decimal(1) for value in (self.commission_rate, self.slippage_rate)):
            raise ValueError('cost rates must be between zero and one')

    def fill_price(self, opening_price, *, buy):
        return Decimal(opening_price) * (1 + self.slippage_rate if buy else 1 - self.slippage_rate)

    def commission(self, fill_price, quantity):
        return fill_price * quantity * self.commission_rate
