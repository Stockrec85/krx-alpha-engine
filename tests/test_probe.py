import importlib.util
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from krx_alpha.ingestion.common import Checkpoints, private_root
from krx_alpha.ingestion.quality import SEOUL, stock_bar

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


def test_legacy_kis_minutes_cannot_enter_raw_comparison(monkeypatch, tmp_path):
    for name in ('KIS_APP_KEY', 'KIS_APP_SECRET', 'KIWOOM_APP_KEY', 'KIWOOM_APP_SECRET'):
        monkeypatch.setenv(name, 'fixture')

    def unexpected_request(*args, **kwargs):
        pytest.fail('Legacy checkpoint verification should require no network requests')

    monkeypatch.setattr(MODULE.requests.Session, 'request', unexpected_request)
    monkeypatch.setattr(MODULE, 'PROVIDERS', ('kis', 'kiwoom'))
    config = yaml.safe_load((ROOT / 'config/data_sources.yaml').read_text(encoding='utf-8'))
    config['sample']['kis_probe_lookback_days'] = []
    config['sample']['close_comparison_dates'] = ['2025-12-01']
    day = date(2025, 12, 1)
    stamp = datetime(2025, 12, 1, 9, tzinfo=SEOUL)
    ticker = '005930'
    legacy_kis = [stock_bar(ticker, (stamp + timedelta(minutes=i)).isoformat(), 1, 'raw',
                            'krx_minute_unverified', 10, 12, 9, 11, 5,
                            timestamp_basis='unverified') for i in range(5)]
    kiwoom = [{**row, 'segment': 'regular', 'timestamp_basis': 'start'} for row in legacy_kis]
    native_five = stock_bar(ticker, stamp.isoformat(), 5, 'raw', 'regular', 10, 12, 9, 11, 25,
                            timestamp_basis='start')
    daily = stock_bar(ticker, str(day), 1440, 'raw', 'daily', 10, 12, 9, 11, 25)
    args = SimpleNamespace(provider='all', broker_env='live', symbol=[ticker], refresh=False,
                           as_of=date(2025, 12, 2), kis_date=[day], kis_minute_label='start',
                           regular_session_date=[day])
    limits = ':'.join(map(str, config['max_pages'].values()))
    kiwoom_limit = config['max_pages']['kiwoom_per_symbol_and_interval']
    kis_version = f'{MODULE.VERSION}:FHKST03010200+FHKST03010230+FHKST03010100:{limits}'
    kiwoom_version = f'{MODULE.VERSION}:ka11080+ka10064:{limits}'
    with Checkpoints(tmp_path) as store:
        history_task = ['history', ticker, str(day)]
        store.run('kis_live', kis_version, history_task, lambda: {'bars': legacy_kis})
        store.run('kis_live', kis_version, ['daily_raw', ticker, str(day)], lambda: {'bars': [daily]})
        for interval, bars in ((1, kiwoom), (5, [native_five])):
            task = ['chart', ticker, interval, str(args.as_of), kiwoom_limit]
            store.run('kiwoom_live', kiwoom_version, task, lambda: {'bars': bars})
        result = MODULE.verify(store, config, args)

    kis = result['providers']['kis']
    assert [task['status'] for task in kis['tasks']] == ['cached', 'cached']
    assert kis['minute_price_basis_unverified_rows'] == 5
    assert kis['price_quality']['issues']['unexplained_grid_gaps'] == 375
    assert result['comparisons']['kis_derived_vs_kiwoom_native_five'] == {
        'status': 'not_comparable', 'reason': 'kis_minute_price_basis_unverified',
        'kis_unverified_minute_rows': 5,
    }
    assert result['comparisons']['kiwoom_derived_vs_native_five']['matched_keys'] == 1


def test_regular_session_diagnostics_separate_partial_and_closing_bars():
    day = date(2025, 12, 1)

    def bar(stamp, interval, volume):
        return stock_bar('005930', f'{day}T{stamp}:00+09:00', interval, 'raw', 'regular',
                         10, 12, 9, 11, volume, timestamp_basis='start')

    continuous = [bar('09:01', 1, 5), bar('09:04', 1, 10), bar('09:00', 5, 15)]
    closing = [bar('15:30', 1, 20), bar('15:30', 5, 20)]
    not_selected = {**bar('09:05', 1, 20), 'timestamp': '2025-12-02T09:05:00+09:00'}
    stats = MODULE.regular_session_diagnostics(
        [*continuous, *closing, bar('15:20', 1, 50), not_selected], {day}, compare_native=True)
    assert stats['complete_five_minute_windows'] == 0
    assert stats['partial_five_minute_windows'] == {'2': 1}
    assert stats['closing_auction_rows'] == {'1': 1, '5': 1}
    for name in ('continuous_comparison', 'partial_comparison', 'closing_auction_comparison'):
        assert stats[name] == {'matched_keys': 1, 'left_only': 0, 'right_only': 0, 'differences': []}

    kis = MODULE.normalize_kis_minute_labels([*continuous[:2], closing[0]], 'end')
    stats = MODULE.regular_session_diagnostics(kis, {day}, compare_native=False)
    assert stats['closing_auction_rows'] == {'1': 1}
    assert stats['partial_five_minute_windows'] == {'2': 1}
    assert 'closing_auction_comparison' not in stats
