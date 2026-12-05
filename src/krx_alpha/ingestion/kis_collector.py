"""KIS domestic chart queries and app authentication."""

from datetime import datetime, timedelta

from .common import AuthenticationFailed, Blocked, CollectorError, records, require_env, safe_code
from .quality import SEOUL, stock_bar

MINUTE_PRICE_BASIS = 'unverified'

ENDPOINTS = {
    'today': ('inquire-time-itemchartprice', 'FHKST03010200'),
    'history': ('inquire-time-dailychartprice', 'FHKST03010230'),
    'daily': ('inquire-daily-itemchartprice', 'FHKST03010100'),
}


def validate_kis(payload):
    if str(payload.get('rt_cd', '')) != '0':
        code = safe_code(payload.get('msg_cd'))
        raise CollectorError('kis_' + code, retryable=code == 'EGW00201')


class KisCollector:
    def __init__(self, transport, environment):
        self.transport = transport
        self.environment = environment
        self.key, self.secret = require_env('KIS_APP_KEY', 'KIS_APP_SECRET')
        self.base = {
            'live': 'https://openapi.koreainvestment.com:9443',
            'paper': 'https://openapivts.koreainvestment.com:29443',
        }[environment]
        self.token = None
        self.authenticated = False

    def authenticate(self):
        if not self.token:
            # Provider examples use one token for a session. Avoid token churn across tasks.
            try:
                payload, _ = self.transport.request(
                    'POST', self.base + '/oauth2/tokenP', label='kis:auth',
                    json={'grant_type': 'client_credentials', 'appkey': self.key,
                          'appsecret': self.secret},
                )
            except CollectorError as error:
                raise AuthenticationFailed(error.code) from None
            token = payload.get('access_token')
            if not isinstance(token, str) or not token:
                raise AuthenticationFailed('kis_token_missing')
            self.token = token
            self.authenticated = True

    def chart(self, kind, params):
        self.authenticate()
        path, tr_id = ENDPOINTS[kind]
        payload, _ = self.transport.request(
            'GET', self.base + '/uapi/domestic-stock/v1/quotations/' + path,
            label='kis:' + tr_id, validate=validate_kis, params=params,
            headers={'authorization': 'Bearer ' + self.token, 'appkey': self.key,
                     'appsecret': self.secret, 'tr_id': tr_id, 'custtype': 'P'},
        )
        return records(payload, 'output2')

    def daily(self, ticker, start, end, *, adjusted=False):
        rows = self.chart('daily', {
            'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': ticker,
            'FID_INPUT_DATE_1': start.strftime('%Y%m%d'), 'FID_INPUT_DATE_2': end.strftime('%Y%m%d'),
            'FID_PERIOD_DIV_CODE': 'D', 'FID_ORG_ADJ_PRC': '0' if adjusted else '1',
        })
        return {'bars': [
            stock_bar(ticker, datetime.strptime(row['stck_bsop_date'], '%Y%m%d').date().isoformat(),
                      1440, 'adjusted' if adjusted else 'raw', 'daily',
                      row['stck_oprc'], row['stck_hgpr'], row['stck_lwpr'], row['stck_clpr'],
                      row['acml_vol'], row.get('acml_tr_pbmn'))
            for row in rows
        ], 'page_sizes': [len(rows)]}

    def minutes(self, ticker, day, *, today=False, max_pages=18):
        if not today and self.environment != 'live':
            raise Blocked('kis_historical_live_only')
        now = datetime.now(SEOUL)
        if today and day != now.date():
            raise CollectorError('kis_today_requires_today')
        target = day.strftime('%Y%m%d')
        upper = min(now.strftime('%H%M%S'), '153000') if today else '153000'
        bars, sizes = [], []
        disposition = 'page_cap'
        for _ in range(max_pages):
            params = {'FID_COND_MRKT_DIV_CODE': 'J', 'FID_INPUT_ISCD': ticker,
                      'FID_INPUT_HOUR_1': upper, 'FID_PW_DATA_INCU_YN': 'N'}
            if today:
                params['FID_ETC_CLS_CODE'] = ''
            else:
                params.update(FID_INPUT_DATE_1=target, FID_FAKE_TICK_INCU_YN='N')
            rows = self.chart('today' if today else 'history', params)
            sizes.append(len(rows))
            dated = [row for row in rows if row.get('stck_bsop_date') == target]
            if not dated:
                disposition = 'empty_or_other_date'
                break
            eligible = [row for row in dated if row['stck_cntg_hour'] <= upper]
            if not eligible:
                disposition = 'cursor_stalled'
                break
            for row in eligible:
                timestamp = datetime.strptime(target + row['stck_cntg_hour'], '%Y%m%d%H%M%S')
                bars.append(stock_bar(
                    ticker, timestamp.replace(tzinfo=SEOUL).isoformat(), 1, MINUTE_PRICE_BASIS,
                    'krx_minute_unverified', row['stck_oprc'], row['stck_hgpr'],
                    row['stck_lwpr'], row['stck_prpr'], row['cntg_vol'],
                    timestamp_basis='unverified',
                ))
            oldest = min(row['stck_cntg_hour'] for row in eligible)
            if oldest <= '090000':
                disposition = 'session_boundary'
                break
            upper = (datetime.strptime(oldest, '%H%M%S') - timedelta(seconds=1)).strftime('%H%M%S')
        return {'bars': bars, 'page_sizes': sizes, 'pagination_stop': disposition}
