from collections import deque
from datetime import date, datetime, timedelta
from io import BytesIO
from zipfile import ZipFile

import pytest
import requests

from krx_alpha.ingestion.common import Blocked, Checkpoints, CollectorError, Pace, Transport
from krx_alpha.ingestion.dart_collector import DartCollector
from krx_alpha.ingestion.kis_collector import KisCollector
from krx_alpha.ingestion.kiwoom_collector import KiwoomCollector
from krx_alpha.ingestion.pykrx_collector import PykrxCollector, PykrxSession
from krx_alpha.ingestion.quality import (
    SEOUL, aggregate_five, check_bars, compare_bars, normalize_kis_minute_labels, stock_bar,
)


class Response:
    def __init__(self, payload=None, *, status=200, headers=None, content=b''):
        self.payload, self.status_code, self.headers = payload, status, headers or {}
        self.content = content

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, *responses):
        self.responses = deque(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        result = self.responses.popleft()
        if isinstance(result, Exception):
            raise result
        return result


def transport(*responses):
    return Transport(Pace(0, 3, sleep=lambda _: None), 2, FakeSession(*responses))


@pytest.fixture
def fake_secrets(monkeypatch):
    for key in ('KIS_APP_KEY', 'KIS_APP_SECRET', 'KIWOOM_APP_KEY', 'KIWOOM_APP_SECRET',
                'DART_API_KEY', 'KRX_ID', 'KRX_PW'):
        monkeypatch.setenv(key, 'fixture-secret')


def test_timeout_backoff_retry_after_and_safe_logs(caplog):
    elapsed = 0.0
    waits = []

    def sleep(seconds):
        nonlocal elapsed
        waits.append(seconds)
        elapsed += seconds

    pace = Pace(0.5, 3, clock=lambda: elapsed, sleep=sleep)
    session = FakeSession(requests.Timeout('sensitive fixture session text'),
                          Response(status=429, headers={'Retry-After': '4'}), Response({'ok': 1}))
    client = Transport(pace, 2, session)
    assert client.request('GET', 'https://example.test', label='provider:chart')[0] == {'ok': 1}
    assert [seconds for seconds in waits if seconds] == [1, 4]
    assert pace.call_count == 3
    assert 'sensitive fixture' not in caplog.text
    assert all(call[2]['timeout'] == (2, 2) and not call[2]['allow_redirects'] for call in session.calls)


def test_retries_are_capped_and_long_quota_wait_is_not_retried():
    for response, expected in [(Response(status=503), 3),
                               (Response(status=429, headers={'Retry-After': '120'}), 1)]:
        client = transport(response, response, response)
        with pytest.raises(CollectorError):
            client.request('GET', 'https://example.test', label='provider:chart')
        assert client.pace.call_count == expected


def test_checkpoint_failure_rolls_back_and_reopen_resumes(tmp_path):
    def fail():
        raise CollectorError('timeout')

    task = ['chart', '005930', 1]
    with Checkpoints(tmp_path) as store:
        with pytest.raises(CollectorError):
            store.run('fixture', 'v1', task, fail)
        assert store.run('fixture', 'v1', task, lambda: {'bars': []})[2] is False
    with Checkpoints(tmp_path) as store:
        data, _, cached = store.run('fixture', 'v1', task, fail)
        assert cached and data == {'bars': []}
        assert store.run('fixture', 'v2', task, lambda: {'bars': []})[2] is False


def kis_row(clock, day='20251201'):
    return {'stck_bsop_date': day, 'stck_cntg_hour': clock, 'stck_oprc': '10',
            'stck_hgpr': '12', 'stck_lwpr': '9', 'stck_prpr': '11', 'cntg_vol': '5'}


def test_kis_historical_cursor_filter_and_account_constraints(fake_secrets):
    client = transport(Response({'access_token': 'fixture-token'}),
                       Response({'rt_cd': '0', 'output2': [kis_row('090200'), kis_row('090100')]}),
                       Response({'rt_cd': '0', 'output2': [kis_row('090000'), kis_row('153000', '20251130')]}))
    start = date(2025, 12, 1)
    result = KisCollector(client, 'live').minutes('005930', start)
    assert [row['timestamp'][11:19] for row in result['bars']] == ['09:02:00', '09:01:00', '09:00:00']
    assert {row['price_basis'] for row in result['bars']} == {'unverified'}
    assert result['page_sizes'] == [2, 2]
    assert result['pagination_stop'] == 'session_boundary'
    assert client.session.calls[-1][2]['params']['FID_INPUT_HOUR_1'] == '090059'
    assert client.session.calls[-1][2]['headers']['tr_id'] == 'FHKST03010230'
    with pytest.raises(Blocked, match='kis_historical_live_only'):
        KisCollector(transport(), 'paper').minutes('005930', start)


def test_kis_today_and_rate_code_never_become_measured_on_error(fake_secrets, caplog):
    client = transport(Response({'access_token': 'fixture-token'}),
                       Response({'rt_cd': '1', 'msg_cd': 'EGW00201', 'msg1': 'fixture-secret'}),
                       Response({'rt_cd': '0', 'output2': []}))
    result = KisCollector(client, 'paper').minutes('005930', datetime.now(SEOUL).date(), today=True)
    assert result['bars'] == []
    assert client.session.calls[-1][2]['headers']['tr_id'] == 'FHKST03010200'
    assert 'fixture-secret' not in caplog.text


def test_kiwoom_rest_pagination_stops_on_repeated_key(fake_secrets):
    row = {'cntr_tm': '20251201090000', 'open_pric': '-10', 'high_pric': '+13',
           'low_pric': '-9', 'cur_prc': '+12', 'trde_qty': '30'}
    page = Response({'return_code': 0, 'result_list': [row]},
                    headers={'cont-yn': 'Y', 'next-key': 'opaque'})
    client = transport(Response({'return_code': 0, 'token': 'fixture-token'}), page, page)
    result = KiwoomCollector(client, 'paper').minutes('005930', 5, max_pages=4)
    assert result['pagination_stop'] == 'cursor_stalled'
    assert result['bars'][0]['close'] == 12
    assert result['bars'][0]['interval_minutes'] == 5
    assert client.session.calls[-1][2]['headers']['next-key'] == 'opaque'
    assert client.session.calls[-1][2]['json']['tic_scope'] == '5'
    assert check_bars(result['bars'])[0]['issues']['duplicates'] == 1


def test_kiwoom_rest_continues_through_requested_date(fake_secrets):
    row = {'open_pric': '10', 'high_pric': '13', 'low_pric': '9',
           'cur_prc': '12', 'trde_qty': '30'}
    client = transport(
        Response({'return_code': 0, 'token': 'fixture-token'}),
        Response({'return_code': 0, 'result_list': [{**row, 'cntr_tm': '20251201153000'}]},
                 headers={'cont-yn': 'Y', 'next-key': 'first'}),
        Response({'return_code': 0, 'result_list': [
            {**row, 'cntr_tm': '20251201090000'}, {**row, 'cntr_tm': '20251128153000'}]},
                 headers={'cont-yn': 'Y', 'next-key': 'second'}),
    )
    day = date(2025, 12, 1)
    result = KiwoomCollector(client, 'paper').minutes('005930', 5, max_pages=4, as_of=day, first_date=day)
    assert result['pagination_stop'] == 'requested_start'
    assert result['page_sizes'] == [1, 2]


def test_kiwoom_rest_terminal_blank_price_row_is_empty(fake_secrets):
    fields = ('cntr_tm', 'open_pric', 'high_pric', 'low_pric', 'cur_prc', 'trde_qty')
    client = transport(Response({'return_code': 0, 'token': 'fixture-token'}),
                       Response({'return_code': 0, 'result_list': [dict.fromkeys(fields, '')]}))
    day = date(2025, 12, 1)
    result = KiwoomCollector(client, 'paper').minutes('005930', 5, max_pages=3, as_of=day, first_date=day)
    assert result['bars'] == []
    assert result['pagination_stop'] == 'provider_end'


def test_dart_company_zip_list_correction_and_financials(fake_secrets):
    data = BytesIO()
    with ZipFile(data, 'w') as zipped:
        zipped.writestr('CORPCODE.xml', '''<result><list><stock_code>005930</stock_code>
        <corp_code>00126380</corp_code><modify_date>20251001</modify_date></list></result>''')
    reports = [
        {'rcept_no': '20251001000001', 'rcept_dt': '20251001', 'report_nm': '사업보고서'},
        {'rcept_no': '20251002000001', 'rcept_dt': '20251002', 'report_nm': '[기재정정]사업보고서'},
    ]
    client = transport(Response(content=data.getvalue()),
                       Response({'status': '000', 'list': [reports[0]], 'total_page': 2}),
                       Response({'status': '000', 'list': reports, 'total_page': 2}),
                       Response({'status': '000', 'list': [{'rcept_no': reports[1]['rcept_no']}]}),
                       Response({'status': '020'}))
    collector = DartCollector(client)
    assert collector.companies()['companies'][0]['ticker'] == '005930'
    filings = collector.filings('00126380', date(2025, 10, 1), date(2025, 12, 1), max_pages=4)
    assert filings['duplicate_receipts'] == 1
    assert [row['correction_candidate'] for row in filings['filings']] == [False, True]
    assert all(row['available_at'] is None and row['correction_of'] is None for row in filings['filings'])
    assert collector.financials('00126380', 2024)['facts'][0]['available_at'] is None
    with pytest.raises(CollectorError, match='dart_020'):
        collector.financials('00126380', 2024)


def test_pykrx_shapes_and_cookie_isolation(fake_secrets, monkeypatch):
    import pandas as pd

    collector = PykrxCollector(transport())
    period = date(2025, 12, 1)
    frame = pd.DataFrame([{'시가': 10, '고가': 12, '저가': 9, '종가': 11,
                           '거래량': 3, '거래대금': 33}],
                         index=pd.DatetimeIndex(['2025-12-01']))
    monkeypatch.setattr(collector, 'call', lambda name, *args, **kwargs:
                        ['005930'] if name == 'get_market_ticker_list' else frame)
    assert collector.universe(period, 'KOSPI')['tickers'] == ['005930']
    assert collector.daily('005930', period, period, False)['bars'][0]['turnover_krw'] == 33
    assert collector.daily('005930', period, period, True)['upstream'] == 'NAVER'
    assert collector.flows('005930', period, period)['rows'][0]['available_at'] is None
    session = PykrxSession(transport().pace, 2)
    observed = FakeSession(Response({}))
    monkeypatch.setattr(session.naver, 'request', observed.request)
    session.request('GET', 'http://fchart.stock.naver.com/sise.nhn',
                    headers={'Cookie': 'sensitive', 'Referer': 'krx', 'Accept': 'text/plain'})
    assert observed.calls[0][1].startswith('https://')
    assert observed.calls[0][2]['headers'] == {'Accept': 'text/plain'}
    collector.session.close()
    session.close()


def test_aggregate_five_quality_and_daily_comparison():
    first = datetime(2025, 12, 1, 9, tzinfo=SEOUL)
    bars = [stock_bar('005930', (first + timedelta(minutes=i)).isoformat(), 1, 'raw',
                      'regular', 10+i, 12+i, 9+i, 11+i, 3, 33, timestamp_basis='start')
            for i in range(5)]
    grouped, = aggregate_five(bars)
    assert (grouped['open'], grouped['high'], grouped['low'], grouped['close'],
            grouped['volume_shares'], grouped['turnover_krw']) == (10, 16, 9, 15, 15, 165)
    assert aggregate_five(bars[:-1]) == []
    assert aggregate_five([*bars, bars[0]]) == []
    partial, = aggregate_five([bars[3], bars[1]], allow_partial=True)
    assert partial['timestamp'] == first.isoformat()
    assert (partial['source_rows'], partial['open'], partial['close'],
            partial['volume_shares'], partial['turnover_krw']) == (2, 11, 14, 6, 66)
    assert aggregate_five([bars[1], bars[1]], allow_partial=True) == []
    invalid = {**bars[1], 'high': 1}
    issue, clean = check_bars([bars[0], bars[0], invalid],
                              [('005930', first.date(), 1, 'regular'),
                               ('000660', first.date(), 1, 'suspended')])
    assert issue['issues'] == {'duplicates': 1, 'invalid_ohlc': 1,
                              'unexplained_grid_gaps': 379, 'outside_regular_grid': 0,
                              'unexpected_bars_during_suspension': 0, 'confirmed_suspended_sessions': 1}
    assert clean == bars[:1]
    assert compare_bars([grouped], [{**grouped, 'close': 17}], ('close',))['differences']
    uncertain = [{**bars[0], 'timestamp_basis': 'unverified'}]
    assert check_bars(normalize_kis_minute_labels(uncertain, 'unknown'))[1] == []
    assert normalize_kis_minute_labels(uncertain, 'end')[0]['timestamp'][11:16] == '08:59'


def test_kiwoom_intraday_flow_keeps_source_clock_and_local_receipt_separate(fake_secrets):
    client = transport(Response({'return_code': 0, 'token': 'fixture-token'}),
                       Response({'return_code': 0, 'opmr_invsr_trde_chart': [
                           {'tm': '100000', 'frgnr_invsr': '-2', 'orgn': '3'}, {'tm': '255500'}
                       ]}))
    result = KiwoomCollector(client, 'paper').intraday_flows('005930')
    row, = result['rows']
    assert row['amounts_krw'] == {'frgnr_invsr': -2_000_000, 'orgn': 3_000_000}
    assert row['received_at'] and row['source_clock'] == '100000'
    assert row['observed_at'] is None and row['available_at'] is None
    assert result['flow_quality']['invalid_clock'] == 1
    assert client.session.calls[-1][2]['headers']['api-id'] == 'ka10064'


def test_pykrx_login_failure_does_not_fall_back_to_anonymous(fake_secrets, monkeypatch, capsys):
    with monkeypatch.context() as no_live_import:
        no_live_import.delenv('KRX_ID')
        no_live_import.delenv('KRX_PW')
        from pykrx.website.comm import auth
    monkeypatch.setattr(auth, 'warmup_krx_session', lambda _: None)
    monkeypatch.setattr(auth, 'login_krx', lambda *args: False)
    collector = PykrxCollector(transport())
    with pytest.raises(Blocked, match='pykrx_login_failed'):
        collector.universe(date(2025, 12, 1), 'KOSPI')
    assert 'fixture-secret' not in capsys.readouterr().out
    collector.session.close()
