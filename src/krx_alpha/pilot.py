"""Read-only source batches for the four-instrument Phase 2 pilot."""

from datetime import date, timedelta

from .ingestion.common import CollectorError
from .ingestion.quality import check_bars

START = date(2025, 12, 1)
END = date(2026, 12, 4)
INSTRUMENTS = {
    '005930': ('삼성전자', 'KOSPI'),
    '068270': ('셀트리온', 'KOSPI'),
    '089030': ('테크윙', 'KOSDAQ'),
    '220100': ('퓨쳐켐', 'KOSDAQ'),
}
VERSIONS = {'kis': 'FHKST03010100:pilot-v1', 'kiwoom': 'ka11080:pilot-v1'}
KIWOOM_MINUTE_INTERVAL = 5


def source_windows(provider, first, last):
    if provider == 'kiwoom':
        yield first, last
        return
    while first <= last:
        end = min(first + timedelta(days=60), last)
        yield first, end
        first = end + timedelta(days=1)


def units(provider):
    for ticker in INSTRUMENTS:
        for first, last in source_windows(provider, START, END):
            yield ticker, first, last


def fetch_batch(provider, collector, ticker, first, last, *, stop_at_start=False):
    if provider == 'kis':
        result = collector.daily(ticker, first, last)
        if result['page_sizes'][0] >= 100:
            raise CollectorError('daily_page_limit')
    else:
        options = {'first_date': first} if stop_at_start else {}
        result = collector.minutes(ticker, KIWOOM_MINUTE_INTERVAL, max_pages=35, as_of=last, **options)
        stops = {'provider_end', 'requested_start'} if stop_at_start else {'provider_end'}
        if result['pagination_stop'] not in stops:
            raise CollectorError('kiwoom_' + result['pagination_stop'])

    if any(row['timestamp'][:10] > str(last) for row in result['bars']):
        raise CollectorError('unexpected_later_date')
    if provider == 'kis' and any(row['timestamp'] < str(first) for row in result['bars']):
        raise CollectorError('unexpected_earlier_date')
    bars = [row for row in result['bars'] if row['timestamp'][:10] >= str(first)]
    quality, clean = check_bars(bars)
    if not clean:
        raise CollectorError('empty_price_batch')
    if quality['issues']:
        raise CollectorError('price_batch_quality_failed')
    # Canonical order makes retrieval order immaterial on an identical refresh.
    return {**result, 'bars': sorted(clean, key=lambda row: row['timestamp'])}
