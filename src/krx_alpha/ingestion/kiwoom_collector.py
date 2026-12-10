"""Kiwoom REST regular-session chart enquiries. Open API+ is a separate product."""

from datetime import datetime

from .common import AuthenticationFailed, CollectorError, now_utc, records, require_env, safe_code
from .quality import SEOUL, stock_bar


def validate_kiwoom(payload):
    if str(payload.get('return_code', '')) != '0':
        raise CollectorError('kiwoom_' + safe_code(payload.get('return_code')))


class KiwoomCollector:
    def __init__(self, transport, environment):
        self.transport = transport
        self.base = {'live': 'https://api.kiwoom.com', 'paper': 'https://mockapi.kiwoom.com'}[environment]
        self.key, self.secret = require_env('KIWOOM_APP_KEY', 'KIWOOM_APP_SECRET')
        self.token = None
        self.authenticated = False

    def authenticate(self):
        if not self.token:
            try:
                payload, _ = self.transport.request(
                    'POST', self.base + '/oauth2/token', label='kiwoom:auth',
                    json={'grant_type': 'client_credentials', 'appkey': self.key,
                          'secretkey': self.secret}, validate=validate_kiwoom,
                )
            except CollectorError as error:
                raise AuthenticationFailed(error.code) from None
            token = payload.get('token')
            if not isinstance(token, str) or not token:
                raise AuthenticationFailed('kiwoom_token_missing')
            self.token = token
            self.authenticated = True

    def chart_pages(self, tr_id, parameters, field, max_pages, *, reached_start=None):
        self.authenticate()
        result, sizes, keys = [], [], set()
        cursor = ''
        disposition = 'page_cap'
        for _ in range(max_pages):
            payload, headers = self.transport.request(
                'POST', self.base + '/api/dostk/chart', label='kiwoom:' + tr_id,
                validate=validate_kiwoom,
                headers={'api-id': tr_id, 'authorization': 'Bearer ' + self.token,
                         'cont-yn': 'Y' if cursor else 'N', 'next-key': cursor},
                json=parameters,
            )
            rows = records(payload, field)
            sizes.append(len(rows))
            received_at = now_utc()
            result.extend((row, received_at) for row in rows)
            if headers.get('cont-yn', 'N').upper() != 'Y':
                disposition = 'provider_end'
                break
            if reached_start is not None and reached_start(rows):
                disposition = 'requested_start'
                break
            cursor = headers.get('next-key', '')
            if not cursor or cursor in keys:
                disposition = 'cursor_stalled'
                break
            keys.add(cursor)
        return result, sizes, disposition

    def minutes(self, ticker, interval, *, max_pages, as_of=None, first_date=None):
        if interval not in (1, 5):
            raise ValueError('only 1- and 5-minute charts are supported')
        parameters = {'stk_cd': ticker, 'tic_scope': str(interval), 'upd_stkpc_tp': '0'}
        if as_of is not None:
            parameters['base_dt'] = as_of.strftime('%Y%m%d')
        reached_start = None
        if first_date is not None:
            cutoff = first_date.strftime('%Y%m%d')

            def reached_start(rows):
                clocks = [datetime.strptime(row['cntr_tm'], '%Y%m%d%H%M%S') for row in rows]
                return (bool(clocks) and clocks == sorted(clocks, reverse=True)
                        and rows[-1]['cntr_tm'][:8] < cutoff)

        rows, sizes, disposition = self.chart_pages(
            'ka11080', parameters, 'result_list', max_pages, reached_start=reached_start,
        )
        fields = ('cntr_tm', 'open_pric', 'high_pric', 'low_pric', 'cur_prc', 'trde_qty')
        if (disposition == 'provider_end' and len(rows) == 1
                and all(rows[0][0].get(field) in (None, '') for field in fields)):
            rows = []
        bars = []
        for row, _ in rows:
            ts = datetime.strptime(row['cntr_tm'], '%Y%m%d%H%M%S').replace(tzinfo=SEOUL)
            # Kiwoom prefixes prices with comparison signs.
            prices = [abs(int(row[field])) for field in
                      ('open_pric', 'high_pric', 'low_pric', 'cur_prc')]
            bars.append(stock_bar(ticker, ts.isoformat(), interval, 'raw', 'regular',
                                  *prices, row['trde_qty'], timestamp_basis='start'))
        return {'bars': bars, 'page_sizes': sizes, 'pagination_stop': disposition}

    def intraday_flows(self, ticker, *, max_pages=1):
        rows, sizes, disposition = self.chart_pages(
            'ka10064', {'stk_cd': ticker, 'mrkt_tp': '000', 'amt_qty_tp': '1', 'trde_tp': '0'},
            'opmr_invsr_trde_chart', max_pages,
        )
        observed, invalid_clock = [], 0
        for row, received_at in rows:
            clock = row.get('tm', '')
            try:
                if len(clock) != 6:
                    raise ValueError('clock must have HHmmss precision')
                datetime.strptime(clock, '%H%M%S')
            except (ValueError, TypeError):
                invalid_clock += 1
                continue
            amounts = {field: int(row[field]) * 1_000_000 for field in (
                'frgnr_invsr', 'orgn', 'invtrt', 'insrnc', 'bank', 'penfnd_etc', 'etc_corp', 'natn',
            ) if row.get(field) not in (None, '')}
            observed.append({'ticker': ticker, 'venue': 'KRX', 'source_clock': clock,
                             'received_at': received_at, 'observed_at': None, 'available_at': None,
                             'quantity_kind': 'net', 'source_amount_unit': 'million_KRW',
                             'amounts_krw': amounts})
        return {'rows': observed, 'page_sizes': sizes, 'pagination_stop': disposition,
                'flow_quality': {'invalid_clock': invalid_clock,
                                 'date_and_provider_availability_unverified': len(observed),
                                 'duplicate_clock': len(observed) - len({r['source_clock'] for r in observed})}}
