"""Published KRX closure evidence for the approved pilot date range."""

from datetime import date, time, timedelta

from .pilot import END, START
from .pilot_storage import EXCEPTIONS

KRX_RULES = 'https://global.krx.co.kr/contents/GLB/06/0602/0602010201/GLB0602010201T1.jsp'
HOLIDAYS_2026 = 'https://www.kasi.re.kr/publication/post/newsMaterial/32031?cPage=5'
KRX_EXTRA_CLOSURES = 'https://strn.krx.co.kr/corebbs5/BHPSTRN0401/list'

CLOSURES = {
    '2025-12-25': ('기독탄신일', KRX_RULES),
    '2025-12-31': ('연말 휴장', EXCEPTIONS[0][3]),
    '2026-01-01': ('신정', HOLIDAYS_2026),
    '2026-02-16': ('설 연휴', HOLIDAYS_2026),
    '2026-02-17': ('설 연휴', HOLIDAYS_2026),
    '2026-02-18': ('설 연휴', HOLIDAYS_2026),
    '2026-03-02': ('삼일절 대체공휴일', HOLIDAYS_2026),
    '2026-05-01': ('근로자의 날', KRX_RULES),
    '2026-05-05': ('어린이날', HOLIDAYS_2026),
    '2026-05-25': ('부처님오신날 대체공휴일', HOLIDAYS_2026),
    '2026-06-03': ('지방선거일', KRX_EXTRA_CLOSURES),
    '2026-07-17': ('제헌절', KRX_EXTRA_CLOSURES),
    '2026-08-17': ('광복절 대체공휴일', HOLIDAYS_2026),
    '2026-09-24': ('추석 연휴', HOLIDAYS_2026),
    '2026-09-25': ('추석 연휴', HOLIDAYS_2026),
    '2026-10-05': ('개천절 대체공휴일', HOLIDAYS_2026),
    '2026-10-09': ('한글날', HOLIDAYS_2026),
}


def pilot_calendar():
    """Return the scheduled days, including closures, without inferring from price data."""
    exceptions = {date.fromisoformat(day): (time.fromisoformat(open_), time.fromisoformat(close), url)
                  for day, open_, close, url in EXCEPTIONS}
    for offset in range((END - START).days + 1):
        day = START + timedelta(days=offset)
        if day.weekday() >= 5:
            yield day, 'closed_weekend', None, None, '주말', KRX_RULES
        elif str(day) in CLOSURES:
            reason, url = CLOSURES[str(day)]
            yield day, 'closed_announced', None, None, reason, url
        elif day in exceptions:
            open_, close, url = exceptions[day]
            yield day, 'open_exception', open_, close, '거래시간 임시 변경', url
        else:
            yield day, 'open_standard_schedule', time(9), time(15, 30), None, KRX_RULES
