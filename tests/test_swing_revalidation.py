from datetime import date, timedelta
from pathlib import Path

import pytest


def test_revalidation_protocol_is_frozen_before_any_result(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / 'scripts'))
    from revalidate_swing_reversal import freeze_protocol, protocol_for

    first = date(2026, 9, 22)
    sealed = [first + timedelta(days=i) for i in range(50)]
    manifest = {'plan_id': 'plan', 'price_revision_hash': 'prices', 'official_inputs_hash': 'official',
                'assumed_costs_bps': {'commission_bps': 5, 'slippage_bps': 5, 'sell_tax_bps': 20}}
    protocol = protocol_for(manifest, sealed)
    assert protocol['last_eligible_entry'] == str(sealed[45])
    assert protocol['stress_costs_bps'] == {'commission_bps': 10, 'slippage_bps': 10, 'sell_tax_bps': 20}
    path = tmp_path / 'protocol.json'
    first_hash = freeze_protocol(path, protocol)
    assert freeze_protocol(path, protocol) == first_hash
    with pytest.raises(ValueError, match='original holdout protocol differs'):
        freeze_protocol(path, {**protocol, 'top_k': 10})
