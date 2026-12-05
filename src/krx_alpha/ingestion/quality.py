"""Validation of row units, session grids and like-for-like provider comparisons."""

from collections import Counter, defaultdict
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

SEOUL = ZoneInfo('Asia/Seoul')
CONTINUOUS_OPEN = time(9)
CLOSING_AUCTION_OPEN = time(15, 20)
CLOSING_AUCTION_PRINT = time(15, 30)


def stock_bar(ticker, timestamp, interval, basis, segment, open_, high, low, close,
              volume, turnover=None, *, timestamp_basis=None):
    return {
        'ticker': ticker, 'timestamp': timestamp, 'interval_minutes': interval,
        'venue': 'KRX', 'segment': segment, 'price_basis': basis,
        'timestamp_basis': timestamp_basis, 'open': int(open_), 'high': int(high),
        'low': int(low), 'close': int(close), 'volume_shares': int(volume),
        'turnover_krw': None if turnover in (None, '') else int(turnover),
    }


def key(row):
    return tuple(row[k] for k in
                 ('ticker', 'venue', 'segment', 'interval_minutes', 'price_basis', 'timestamp'))


def source_timestamp(row):
    return datetime.fromisoformat(row.get('original_timestamp', row['timestamp'])).astimezone(SEOUL)


def check_bars(bars, spans=(), today=None):
    """Spans describe independently confirmed open or suspended regular sessions."""
    seen, issues = {}, Counter()
    observed = defaultdict(set)
    eligible = {}
    for row in bars:
        row_key = key(row)
        if row_key in seen:
            issues['duplicates'] += 1
            if seen[row_key] != row:
                issues['conflicting_duplicates'] += 1
                eligible[row_key] = None
            continue
        seen[row_key] = row
        ticker, venue, segment, interval, _, timestamp = row_key
        low, high = row['low'], row['high']
        volume, turnover = row['volume_shares'], row['turnover_krw']
        if not low <= min(row['open'], row['close']) <= max(row['open'], row['close']) <= high or low < 0:
            issues['invalid_ohlc'] += 1
            continue
        if volume < 0 or (turnover is not None and turnover < 0):
            issues['invalid_units_or_sign'] += 1
            continue
        if low == 0:
            # Some daily feeds represent a halted/no-trade day with zero OHLC.
            issues['zero_price_needs_event_evidence'] += 1
            continue
        if interval < 1440:
            if row['timestamp_basis'] != 'start':
                issues['unverified_minute_label'] += 1
                continue
            ts = datetime.fromisoformat(timestamp).astimezone(SEOUL)
            if ts.second or ts.microsecond or ts.minute % interval:
                issues['invalid_minute_alignment'] += 1
                continue
            if today and ts + timedelta(minutes=interval) > today:
                issues['unfinished_bar'] += 1
                continue
        eligible[row_key] = row
    clean = [row for row in eligible.values() if row]
    for row in clean:
        if row['interval_minutes'] < 1440:
            ts = datetime.fromisoformat(row['timestamp']).astimezone(SEOUL)
            group = (row['ticker'], row['venue'], row['segment'], row['interval_minutes'], ts.date())
            if source_timestamp(row).time() == CLOSING_AUCTION_PRINT:
                ts = datetime.combine(ts.date(), CLOSING_AUCTION_PRINT, SEOUL)
            observed[group].add(ts)
    covered = 0
    for ticker, day, interval, session_state in spans:
        covered += 1
        found = observed[ticker, 'KRX', 'regular', interval, day]
        if session_state == 'suspended':
            issues['unexpected_bars_during_suspension'] += len(found)
            if not found:
                issues['confirmed_suspended_sessions'] += 1
        elif session_state == 'regular':
            start = datetime.combine(day, CONTINUOUS_OPEN, SEOUL)
            end = datetime.combine(day, CLOSING_AUCTION_OPEN, SEOUL)
            continuous_minutes = (end - start) // timedelta(minutes=1)
            expected = {start + timedelta(minutes=n) for n in range(0, continuous_minutes, interval)}
            issues['unexplained_grid_gaps'] += len(expected - found)
            issues['outside_regular_grid'] += sum(
                not CLOSING_AUCTION_OPEN <= stamp.time() <= CLOSING_AUCTION_PRINT
                for stamp in found - expected)
    return {'rows': len(bars), 'unique': len(seen), 'clean': len(clean),
            'confirmed_session_checks': covered, 'issues': dict(issues)}, clean


def normalize_kis_minute_labels(bars, convention):
    """Only call after the operator verifies the provider's clock convention."""
    if convention == 'unknown':
        return bars
    result = []
    for row in bars:
        ts = datetime.fromisoformat(row['timestamp'])
        if convention == 'end':
            ts -= timedelta(minutes=1)
        result.append({**row, 'timestamp': ts.isoformat(), 'timestamp_basis': 'start',
                       'segment': 'regular', 'original_timestamp': row['timestamp']})
    return result


def split_regular_session(bars, dates):
    """Split ordinary KRX dates into continuous trading and closing observations."""
    continuous, closing = [], []
    for row in bars:
        if row['segment'] != 'regular' or row['timestamp_basis'] != 'start':
            continue
        stamp = datetime.fromisoformat(row['timestamp']).astimezone(SEOUL)
        if stamp.date() not in dates:
            continue
        source = source_timestamp(row)
        if source.time() == CLOSING_AUCTION_PRINT:
            closing.append({**row, 'timestamp': source.isoformat(), 'segment': 'closing_auction'})
        elif CONTINUOUS_OPEN <= stamp.time() < CLOSING_AUCTION_OPEN:
            continuous.append(row)
    return continuous, closing


def aggregate_five(bars, *, allow_partial=False):
    """Aggregate unique observations without filling missing minutes."""
    windows = defaultdict(dict)
    for row in bars:
        if (row['interval_minutes'] != 1 or row['segment'] != 'regular' or
                row['timestamp_basis'] != 'start'):
            continue
        stamp = datetime.fromisoformat(row['timestamp']).astimezone(SEOUL)
        if not CONTINUOUS_OPEN <= stamp.time() < CLOSING_AUCTION_PRINT or stamp.second or stamp.microsecond:
            continue
        start = stamp.replace(minute=(stamp.minute // 5) * 5)
        window = (row['ticker'], row['venue'], row['price_basis'], start)
        if stamp in windows[window]:
            windows[window][stamp] = None
        else:
            windows[window][stamp] = row
    output = []
    for (_, _, _, start), slots in sorted(windows.items()):
        if None in slots.values() or (not allow_partial and len(slots) != 5):
            continue
        series = [slots[stamp] for stamp in sorted(slots)]
        turnovers = [row['turnover_krw'] for row in series]
        output.append({**series[0], 'timestamp': start.isoformat(), 'interval_minutes': 5,
                       'source_rows': len(series), 'open': series[0]['open'], 'close': series[-1]['close'],
                       'high': max(row['high'] for row in series),
                       'low': min(row['low'] for row in series),
                       'volume_shares': sum(row['volume_shares'] for row in series),
                       'turnover_krw': sum(turnovers) if None not in turnovers else None})
    return output


def compare_bars(left, right, fields):
    first, second = ({key(row): row for row in bars} for bars in (left, right))
    shared = first.keys() & second.keys()
    differences = [list(k) for k in sorted(shared)
                   if any(first[k][field] != second[k][field] for field in fields)]
    return {'matched_keys': len(shared), 'left_only': len(first.keys() - second.keys()),
            'right_only': len(second.keys() - first.keys()), 'differences': differences}
