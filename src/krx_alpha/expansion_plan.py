"""Plan a bounded price backfill from dated KRX memberships."""

from collections import Counter, defaultdict

from .historical_universe import MARKETS
from .pilot import INSTRUMENTS, VERSIONS, source_windows
from .pilot_calendar import pilot_calendar
from .pilot_storage import canonical_json, digest

PER_MARKET = 50
CHANGE_SAMPLE = 10


def membership_spans(rows, positions):
    """Group consecutive trading days with an unchanged provider ticker and market."""
    spans = []
    previous = -2
    for day, ticker, market in sorted(rows):
        if spans and positions[day] == previous + 1 and (ticker, market) == spans[-1][:2]:
            spans[-1] = (ticker, market, spans[-1][2], day)
        else:
            spans.append((ticker, market, day, day))
        previous = positions[day]
    return spans


def select_market(candidates, market, reused):
    ordered = sorted(candidates, key=lambda item: (digest(item['isin']), item['isin']))
    if len(ordered) < PER_MARKET:
        raise ValueError(f'{market} has only {len(ordered)} eligible common stocks')
    selected = []
    for item in ordered:
        ticker = item['spans'][-1][0]
        if ticker in INSTRUMENTS and ticker not in reused:
            selected.append(item)
    changes = sum(item['membership_changed'] for item in selected)
    for item in ordered:
        if item['membership_changed'] and item not in selected and changes < CHANGE_SAMPLE:
            selected.append(item)
            changes += 1
    return (selected + [item for item in ordered if item not in selected])[:PER_MARKET]


def select_dated_cohort(rows, preferred_isins):
    """Prefer the existing sample and fill each market from the dated common-stock list."""
    cohort = {}
    for market in MARKETS:
        eligible = [(isin, ticker, name) for isin, ticker, member_market, share_class, name in rows
                    if member_market == market and share_class == '보통주']
        if len(eligible) < PER_MARKET:
            raise ValueError(f'{market} has fewer than {PER_MARKET} eligible common stocks')
        eligible.sort(key=lambda item: (item[0] not in preferred_isins, digest(item[0]), item[0]))
        cohort.update({ticker: (isin, name, market) for isin, ticker, name in eligible[:PER_MARKET]})
    return cohort


def require_trading_days(days, snapshots):
    missing = sorted(set(days) - snapshots.keys())
    if missing:
        raise ValueError(f'KRX master covers {len(days) - len(missing)}/{len(days)} trading days '
                         f'(first missing {missing[0]})')


def build_plan(days, snapshots, members, reused):
    require_trading_days(days, snapshots)
    positions = {day: index for index, day in enumerate(days)}
    by_instrument = defaultdict(list)
    for day, isin, ticker, market in members:
        if day in positions:
            by_instrument[isin].append((day, ticker, market))

    by_market = defaultdict(list)
    for isin, rows in by_instrument.items():
        spans = membership_spans(rows, positions)
        market = spans[-1][1]
        by_market[market].append({
            'isin': isin, 'selection_market': market,
            'membership_changed': len(rows) != len(days) or len(spans) != 1,
            'spans': spans,
        })
    selected = [item for market in MARKETS for item in select_market(by_market[market], market, reused)]
    jobs, blocked = [], []
    for instrument in selected:
        for ticker, market, first, last in instrument['spans']:
            traits = {'isin': instrument['isin'], 'ticker': ticker, 'market': market}
            if ticker in reused:
                blocked.append({**traits, 'from': str(first), 'to': str(last),
                                'reason': 'ticker_maps_to_multiple_isins'})
                continue
            for provider in VERSIONS:
                for window_start, window_end in source_windows(provider, first, last):
                    jobs.append({**traits, 'provider': provider, 'from': str(window_start),
                                 'to': str(window_end)})

    selected = [{**item, 'spans': [{'ticker': ticker, 'market': market, 'from': str(first), 'to': str(last)}
                                   for ticker, market, first, last in item['spans']]}
                for item in selected]
    return {
        'plan_version': 1, 'from': str(days[0]), 'to': str(days[-1]),
        'universe_snapshots': {str(day): snapshots[day] for day in days},
        'securities': selected, 'jobs': jobs, 'blocked_spans': blocked,
        'job_counts': dict(Counter(job['provider'] for job in jobs)),
    }


def read_plan(db):
    """Read one consistent version of the private universe and construct a plan."""
    days = [day for day, status, *_ in pilot_calendar() if status.startswith('open_')]
    db.begin()
    snapshots = dict(db.execute("""
        SELECT DISTINCT trade_date, snapshot_id FROM latest_universe_members
        WHERE trade_date IN (SELECT unnest(?::DATE[]))
    """, [days]).fetchall())
    require_trading_days(days, snapshots)
    members = db.execute("""
        SELECT trade_date, isin, ticker, market FROM latest_universe_members
        WHERE trade_date IN (SELECT unnest(?::DATE[])) AND share_class = ?
    """, [days, '보통주']).fetchall()
    reused = {ticker for ticker, in db.execute("""
        SELECT ticker FROM latest_universe_members WHERE trade_date IN (SELECT unnest(?::DATE[]))
        GROUP BY ticker HAVING count(DISTINCT isin) > 1
    """, [days]).fetchall()}
    db.commit()
    return build_plan(days, snapshots, members, reused)


def plan_id(plan):
    return digest(canonical_json(plan))
