"""Cash, long positions and realized trades for the offline engine."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from .costs import Costs


@dataclass(frozen=True)
class Fill:
    ticker: str
    at: datetime
    opening_price: int
    price: Decimal
    quantity: int
    commission: Decimal

    @property
    def gross(self):
        return self.price * self.quantity


@dataclass(frozen=True)
class Position:
    entry: Fill
    signal_at: datetime
    exit_at: datetime
    isin: str | None


@dataclass(frozen=True)
class Trade:
    position: Position
    exit: Fill

    @property
    def net_pnl(self):
        entry = self.position.entry
        return self.exit.gross - self.exit.commission - entry.gross - entry.commission


class Portfolio:
    def __init__(self, cash: Decimal, costs: Costs):
        if cash <= 0:
            raise ValueError('initial cash must be positive')
        self.cash = cash
        self.costs = costs
        self.positions = {}
        self.trades = []
        self.marks = {}

    def buy(self, ticker, opening_price, at, allocation, *, signal_at, exit_at, isin):
        if ticker in self.positions:
            return False
        price = self.costs.fill_price(opening_price, buy=True)
        unit = price + self.costs.commission(price, 1)
        quantity = int(min(self.cash, allocation) // unit)
        if quantity < 1:
            return False
        fill = Fill(ticker, at, opening_price, price, quantity, self.costs.commission(price, quantity))
        self.cash -= fill.gross + fill.commission
        self.positions[ticker] = Position(fill, signal_at, exit_at, isin)
        self.marks[ticker] = opening_price
        return True

    def sell(self, ticker, opening_price, at):
        position = self.positions.pop(ticker)
        quantity = position.entry.quantity
        price = self.costs.fill_price(opening_price, buy=False)
        fill = Fill(ticker, at, opening_price, price, quantity, self.costs.commission(price, quantity))
        self.cash += fill.gross - fill.commission
        self.trades.append(Trade(position, fill))

    def equity(self):
        return self.cash + sum(Decimal(self.marks[ticker]) * position.entry.quantity
                               for ticker, position in self.positions.items())
