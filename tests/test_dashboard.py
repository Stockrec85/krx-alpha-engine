"""Headless Chromium regression tests against an isolated local Pages-style root."""

import functools
import json
import os
import shutil
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope='module')
def base_url(tmp_path_factory):
    root = tmp_path_factory.mktemp('pages') / 'krx-alpha-engine'
    (root / 'data').mkdir(parents=True)
    shutil.copyfile(ROOT / 'index.html', root / 'index.html')
    for name in ('project_status.json', 'data_source_status.json'):
        shutil.copyfile(ROOT / 'data' / name, root / 'data' / name)
    server = ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(
        SimpleHTTPRequestHandler, directory=root.parent))
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}/krx-alpha-engine/'
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


@pytest.fixture(scope='module')
def browser():
    with sync_playwright() as playwright:
        executable = os.getenv('KRX_CHROMIUM_EXECUTABLE')
        options = {'executable_path': executable} if executable else {}
        instance = playwright.chromium.launch(**options)
        yield instance
        instance.close()


def test_legacy_dashboard_and_new_source_status(browser, base_url):
    page = browser.new_page(viewport={'width': 1280, 'height': 900})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base_url)
    expect(page.locator('#count')).to_have_text('1 / 16 단계')
    expect(page.locator('#percent')).to_have_text('6%')
    expect(page.get_by_role('tab')).to_have_count(7)
    page.get_by_role('button', name='전체 체크리스트 →').click()
    expect(page.locator('#status-0')).to_have_text('검증 완료')
    expect(page.locator('#status-1')).to_have_text('보류')
    page.locator('#p3').check()
    page.reload()
    page.get_by_role('tab', name='개발 로드맵').click()
    expect(page.locator('#p3')).to_be_checked()
    page.once('dialog', lambda dialog: dialog.accept())
    page.get_by_role('button', name='체크 초기화').click()
    expect(page.locator('#p3')).not_to_be_checked()
    page.get_by_role('tab', name='개요').click()
    page.get_by_role('button', name='단타 전략 보기 →').click()
    expect(page.locator('#dayRows tr')).to_have_count(12)
    page.get_by_role('tab', name='스윙 엔진').click()
    expect(page.locator('#swingRows tr')).to_have_count(12)
    page.get_by_role('tab', name='수익성 검증').click()
    expect(page.locator('#ev')).to_have_text('+1.50%')
    page.locator('#win').evaluate("input => {input.value = 50; input.dispatchEvent(new Event('input'))}")
    expect(page.locator('#ev')).to_have_text('+0.70%')
    page.get_by_role('tab', name='벤치마킹').click()
    expect(page.locator('#benchRows a[target=_blank]')).to_have_count(9)
    page.get_by_role('tab', name='데이터 수집 현황').click()
    expect(page.locator('#sourceCards article')).to_have_count(5)
    card = page.locator('#sourceCards article').filter(has_text='한국투자증권')
    expect(card.get_by_role('heading', name='모의 응답 테스트')).to_be_visible()
    expect(card.get_by_role('heading', name='실제 API 실측')).to_be_visible()
    expect(card.get_by_text('실측', exact=True)).to_have_count(2)
    status = json.loads((ROOT / 'data/data_source_status.json').read_text(encoding='utf-8'))
    kis = next(provider for provider in status['providers'] if provider['id'] == 'kis')
    expect(card.get_by_text(str(kis['live']['row_count']), exact=True)).to_be_visible()
    expect(page.locator('#sourceCards article').filter(has_text='키움 REST API').get_by_text('보류', exact=True)).to_have_count(2)
    assert not errors
    page.close()


@pytest.mark.parametrize('status_body', [None, '{', '{"schema_version":1,"providers":[]}'])
def test_mobile_json_error_preserves_existing_features(browser, base_url, status_body):
    page = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    page.route('**/data/data_source_status.json', lambda route: route.fulfill(
        status=404 if status_body is None else 200, body=status_body or 'Not found'))
    page.route('**/data/project_status.json', lambda route: route.fulfill(status=404))
    page.goto(base_url)
    expect(page.locator('#count')).to_have_text('공용 진행률 조회 불가')
    page.get_by_role('tab', name='데이터 수집 현황').click()
    expect(page.locator('#sourceSummary')).to_have_text('공급처 상태를 불러올 수 없습니다.')
    expect(page.locator('#sourceCards article')).to_have_count(0)
    page.get_by_role('tab', name='스윙 엔진').click()
    expect(page.locator('#swingRows tr')).to_have_count(12)
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.close()


def test_mobile_renders_data_cards_without_horizontal_overflow(browser, base_url):
    page = browser.new_page(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    page.goto(base_url)
    page.get_by_role('tab', name='데이터 수집 현황').click()
    expect(page.locator('#sourceCards article')).to_have_count(5)
    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    page.close()
