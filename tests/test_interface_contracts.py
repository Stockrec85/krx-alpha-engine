from dataclasses import fields
from typing import get_type_hints

import duckdb
import pytest

from krx_alpha.historical_universe import initialize as initialize_universe
from krx_alpha.pilot_storage import initialize
from krx_alpha.strategy.base import Bar, SignalContext, Strategy
from krx_alpha.strategy.day import DayStrategy
from krx_alpha.strategy.swing import SwingStrategy


def test_data_consumers_have_source_identity_availability_and_revision_columns():
    with duckdb.connect() as db:
        initialize(db)
        initialize_universe(db)
        for relation, expected in (
            ('current_price_bars', {'source_id', 'ticker', 'trade_date', 'interval_minutes',
                                    'price_basis', 'available_at', 'revision', 'bar_sha256', 'batch_id'}),
            ('latest_universe_members', {'trade_date', 'ticker', 'isin', 'origin',
                                         'snapshot_id', 'available_at'}),
            ('universe_receipts', {'snapshot_id', 'received_at'}),
        ):
            columns = {row[0] for row in db.execute(f'DESCRIBE {relation}').fetchall()}
            assert expected <= columns


@pytest.mark.parametrize(('strategy', 'cadence'), [(DayStrategy(), 'day'), (SwingStrategy(), 'swing')])
def test_reference_strategies_implement_the_engine_contract(strategy, cadence):
    assert all(hasattr(strategy, name) for name in get_type_hints(Strategy))
    assert strategy.cadence == cadence
    assert strategy.interval_minutes > 0
    assert strategy.history_limit > 0
    assert callable(strategy.should_enter)
    assert {'as_of', 'history', 'sessions', 'session_index'} <= {field.name for field in fields(SignalContext)}
    assert {'opens', 'ends', 'available_at', 'revision'} <= {field.name for field in fields(Bar)}
