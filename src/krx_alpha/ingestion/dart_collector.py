"""OpenDART company-code mapping, filing history and financial statements."""

from io import BytesIO
from zipfile import BadZipFile, ZipFile
from xml.etree import ElementTree

from .common import CollectorError, records, require_env, safe_code

BASE = 'https://opendart.fss.or.kr/api/'


def validate_dart(payload):
    status = payload.get('status')
    if status not in ('000', '013'):
        # 020 can be an exhausted quota for the day. Leave it for a subsequent run.
        raise CollectorError('dart_' + safe_code(status), retryable=status == '800')


class DartCollector:
    def __init__(self, transport):
        self.transport = transport
        self.key, = require_env('DART_API_KEY')
        self.authenticated = False

    def companies(self):
        archive = self.transport.request(
            'GET', BASE + 'corpCode.xml', label='dart:corpCode', binary=True,
            params={'crtfc_key': self.key},
        )
        try:
            with ZipFile(BytesIO(archive)) as zipped:
                info = zipped.getinfo('CORPCODE.xml')
                if info.file_size > 64_000_000:
                    raise CollectorError('dart_corpcode_too_large')
                xml = ElementTree.fromstring(zipped.read(info))
        except BadZipFile:
            try:
                code = ElementTree.fromstring(archive).findtext('status')
            except ElementTree.ParseError:
                code = None
            raise CollectorError('dart_' + safe_code(code)) from None
        except (KeyError, ElementTree.ParseError):
            raise CollectorError('dart_invalid_corpcode') from None
        self.authenticated = True
        return {'companies': [
            {'ticker': item.findtext('stock_code', '').strip(),
             'corp_code': item.findtext('corp_code', '').strip(),
             'modified_on': item.findtext('modify_date', '').strip()}
            for item in xml.findall('list') if item.findtext('stock_code', '').strip()
        ]}

    def get(self, path, **params):
        payload, _ = self.transport.request(
            'GET', BASE + path, label='dart:' + path, validate=validate_dart,
            params={'crtfc_key': self.key, **params},
        )
        if payload.get('status') == '000':
            self.authenticated = True
        return payload

    def filings(self, corp, start, end, *, max_pages):
        items, sizes = [], []
        disposition = 'page_cap'
        for page in range(1, max_pages + 1):
            payload = self.get('list.json', corp_code=corp, bgn_de=start.strftime('%Y%m%d'),
                               end_de=end.strftime('%Y%m%d'), last_reprt_at='N',
                               sort='date', sort_mth='asc', page_count=100, page_no=page)
            rows = [] if payload['status'] == '013' else records(payload, 'list')
            sizes.append(len(rows))
            for row in rows:
                items.append({
                    **row,
                    'correction_candidate': str(row.get('report_nm', '')).lstrip().startswith(('[기재정정]', '[첨부정정]', '[정정]')),
                    'correction_of': None,
                    'published_at': None,
                    'publication_precision': 'date',
                    'available_at': None,
                })
            if not rows or page >= int(payload['total_page']):
                disposition = 'provider_end'
                break
        unique = {row['rcept_no']: row for row in items}
        return {'filings': list(unique.values()), 'page_sizes': sizes,
                'duplicate_receipts': len(items) - len(unique), 'pagination_stop': disposition}

    def financials(self, corp, year):
        payload = self.get('fnlttSinglAcntAll.json', corp_code=corp, bsns_year=year,
                           reprt_code='11011', fs_div='CFS')
        rows = [] if payload['status'] == '013' else records(payload, 'list')
        return {'facts': [{**row, 'available_at': None} for row in rows]}
