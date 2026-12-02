"""Pinned PyKRX 1.2.10 adapter with a bounded, host-specific session."""

import contextlib
import importlib.metadata
import io
import os
from urllib.parse import urlsplit, urlunsplit

import requests

from .common import Blocked, CollectorError, require_env
from .quality import stock_bar

NAVER = 'fchart.stock.naver.com'
KRX = 'data.krx.co.kr'


class PykrxSession(requests.Session):
    def __init__(self, pace, timeout):
        super().__init__()
        self.pace, self.timeout = pace, timeout
        self.naver = requests.Session()

    def request(self, method, url, **kwargs):
        target = urlsplit(url)
        if target.hostname not in (KRX, NAVER):
            raise CollectorError('pykrx_unexpected_host')
        request = super().request
        headers = {k: v for k, v in (kwargs.get('headers') or {}).items() if k.lower() != 'cookie'}
        if target.hostname == NAVER:
            # PyKRX 1.2.10 shares KRX headers with Naver's adjusted-price reader.
            # Use a separate cookie jar and HTTPS for that host.
            request = self.naver.request
            kwargs['headers'] = {k: v for k, v in headers.items()
                                 if k.lower() not in ('authorization', 'referer')}
            url = urlunsplit(target._replace(scheme='https'))
        else:
            kwargs['headers'] = headers
        kwargs['timeout'] = (self.timeout, self.timeout)
        kwargs['allow_redirects'] = False

        def operation():
            try:
                response = request(method, url, **kwargs)
            except (requests.Timeout, requests.ConnectionError):
                raise CollectorError('pykrx_network_error', retryable=True) from None
            except requests.RequestException:
                raise CollectorError('pykrx_request_failed') from None
            if not 200 <= response.status_code < 300:
                hint = response.headers.get('Retry-After', '')
                delay = int(hint) if hint.isascii() and hint.isdigit() else None
                retryable = response.status_code in (429, 500, 502, 503, 504)
                raise CollectorError('pykrx_http_' + str(response.status_code),
                                     retryable=retryable and (delay is None or delay <= 60),
                                     retry_after=delay)
            return response

        return self.pace.run(operation, 'pykrx:' + target.hostname)

    def close(self):
        self.naver.close()
        super().close()


class PykrxCollector:
    def __init__(self, transport):
        self.login_id, self.password = require_env('KRX_ID', 'KRX_PW')
        self.version = importlib.metadata.version('pykrx')
        self.session = PykrxSession(transport.pace, transport.timeout)
        self.authenticated = False
        self.krx_session = None

    def call(self, name, *args, **kwargs):
        # PyKRX's module initializer attempts login and prints the account ID.
        # Disable that initializer and own the authenticated session in this CLI process.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            if self.krx_session is None or not self.krx_session.is_valid():
                saved = {k: os.environ.pop(k, None) for k in ('KRX_ID', 'KRX_PW')}
                try:
                    from pykrx import stock
                    from pykrx.website.comm import auth
                finally:
                    os.environ.update({k: v for k, v in saved.items() if v is not None})
                auth.warmup_krx_session(self.session)
                if not auth.login_krx(self.login_id, self.password, self.session):
                    self.authenticated = False
                    raise Blocked('pykrx_login_failed')
                self.krx_session = auth.KRXSession(session=self.session, is_authenticated=True)
                auth.set_auth_session(self.krx_session)
                self.authenticated = True
            from pykrx import stock
            try:
                return getattr(stock, name)(*args, **kwargs)
            except CollectorError:
                raise
            except (KeyError, ValueError, TypeError, IndexError):
                raise CollectorError('pykrx_unexpected_response') from None

    def universe(self, day, market):
        return {'tickers': self.call('get_market_ticker_list', day.strftime('%Y%m%d'), market)}

    def daily(self, ticker, start, end, adjusted):
        frame = self.call('get_market_ohlcv_by_date', date_arg(start), date_arg(end),
                          ticker, adjusted=adjusted)
        return {'upstream': 'NAVER' if adjusted else 'KRX', 'bars': [
            stock_bar(ticker, timestamp.date().isoformat(), 1440,
                      'adjusted' if adjusted else 'raw', 'daily',
                      row['시가'], row['고가'], row['저가'], row['종가'],
                      row['거래량'], row.get('거래대금'))
            for timestamp, row in frame.iterrows()
        ]}

    def flows(self, ticker, start, end):
        frame = self.call('get_market_trading_value_by_date', date_arg(start), date_arg(end), ticker)
        rows = frame_records(frame)
        return {'rows': [{**row, 'interval': 'daily', 'amount_unit': 'KRW',
                          'observed_at': None, 'available_at': None} for row in rows]}

    def index(self, ticker, start, end):
        frame = self.call('get_index_ohlcv_by_date', date_arg(start), date_arg(end), ticker)
        return {'rows': frame_records(frame)}


def date_arg(day):
    return day.strftime('%Y%m%d')


def frame_records(frame):
    return [
        {'date': day.date().isoformat(), **{str(k): v for k, v in row.items()}}
        for row, day in zip(frame.to_dict('records'), frame.index)
    ]
