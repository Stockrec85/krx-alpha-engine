import importlib.util
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from krx_alpha.ingestion.common import Checkpoints, private_root

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('verify_data_sources', ROOT / 'scripts/verify_data_sources.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_missing_credentials_report_preserves_unknown_measurements(monkeypatch, tmp_path):
    for key in ('KIS_APP_KEY', 'KIS_APP_SECRET', 'KIWOOM_APP_KEY', 'KIWOOM_APP_SECRET',
                'DART_API_KEY', 'KRX_ID', 'KRX_PW'):
        monkeypatch.delenv(key, raising=False)
    config = yaml.safe_load((ROOT / 'config/data_sources.yaml').read_text(encoding='utf-8'))
    args = SimpleNamespace(provider='all', broker_env='paper', symbol=['005930'],
                           refresh=False, as_of=date(2026, 12, 2))
    with Checkpoints(tmp_path) as store:
        output = MODULE.verify(store, config, args)
    assert all(result == {'status': 'blocked', 'authentication': 'unavailable',
                          'reason': 'missing_credentials', 'requests_this_run': 0}
               for result in output['providers'].values())
    assert output['comparisons'] == {}
    public = json.loads((ROOT / 'data/data_source_status.json').read_text(encoding='utf-8'))
    blocked = [source for source in public['providers'] if source['live']['connection'] == 'blocked']
    assert blocked
    assert all(source['live']['row_count'] is None for source in blocked)
    assert all(source['live']['first_date'] is None for source in blocked)


def test_private_output_refuses_checkout(tmp_path):
    checkout = tmp_path / 'checkout'
    checkout.mkdir()
    with pytest.raises(ValueError, match='outside'):
        private_root(checkout / 'data', checkout)
    assert private_root(tmp_path / 'external', checkout).is_dir()


def test_provider_request_and_resume_keep_real_and_cached_rows_distinct(monkeypatch, tmp_path):
    class Reply:
        status_code = 200
        headers = {'cont-yn': 'N'}

        def __init__(self, data):
            self.data = data

        def json(self):
            return self.data

    class Session:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def request(self, method, url, **kwargs):
            if url.endswith('/oauth2/token'):
                return Reply({'return_code': 0, 'token': 'fixture-token'})
            assert url.endswith('/api/dostk/chart')
            assert kwargs['headers']['api-id'] == 'ka11080'
            return Reply({'return_code': 0, 'result_list': [
                {'cntr_tm': '20251201090000', 'open_pric': '10', 'high_pric': '12',
                 'low_pric': '9', 'cur_prc': '11', 'trde_qty': '5'},
            ]})

    monkeypatch.setenv('KIWOOM_APP_KEY', 'fixture')
    monkeypatch.setenv('KIWOOM_APP_SECRET', 'fixture')
    monkeypatch.setattr(MODULE.requests, 'Session', Session)
    config = yaml.safe_load((ROOT / 'config/data_sources.yaml').read_text(encoding='utf-8'))
    config['min_interval_seconds']['kiwoom_paper'] = 0
    args = SimpleNamespace(provider='kiwoom', broker_env='paper', symbol=['005930'],
                           refresh=False, as_of=date(2025, 12, 1), regular_session_date=[],
                           kis_minute_label='unknown')
    with Checkpoints(tmp_path) as store:
        first = MODULE.verify(store, config, args)['providers']['kiwoom']
        second = MODULE.verify(store, config, args)['providers']['kiwoom']
    assert first['authentication'] == 'confirmed_this_run'
    assert [task['status'] for task in first['tasks']] == ['measured', 'measured']
    assert first['requests_this_run'] == 3
    assert first['price_quality']['rows'] == 2
    assert second['authentication'] == 'previously_measured'
    assert [task['status'] for task in second['tasks']] == ['cached', 'cached']
    assert second['requests_this_run'] == 0
