"""End-to-end checks against the real Flask app and a temporary SQLite database."""
import os
from pathlib import Path
from threading import Thread

import pytest
from werkzeug.serving import make_server

from backend.app import create_app
from backend.database import initialize

playwright = pytest.importorskip('playwright.sync_api')


@pytest.fixture(scope='module')
def browser():
    with playwright.sync_playwright() as session:
        channel = os.getenv('BROWSER_CHANNEL')
        client = session.chromium.launch(channel=channel) if channel else session.chromium.launch()
        yield client
        client.close()


@pytest.fixture
def server(tmp_path):
    path = tmp_path / 'browser.db'
    initialize(path)
    app = create_app({'TESTING': True, 'DATABASE_PATH': path, 'APP_ENV': 'development'})
    server = make_server('127.0.0.1', 0, app, threaded=True)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown()
    worker.join()
    server.server_close()


def new_page(browser, width=390, reduced='reduce'):
    context = browser.new_context(viewport={'width': width, 'height': 844}, reduced_motion=reduced,
                                  is_mobile=width < 500, has_touch=width < 500)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    return context, page, errors


def test_creation_and_public_gallery(browser, server):
    first, page, errors = new_page(browser, reduced='no-preference')
    page.goto(server)
    expect = playwright.expect
    expect(page.locator('[data-count]')).to_have_text('0')
    page.get_by_role('link', name='去看邮园的雪').click()
    expect(page.get_by_text('第一片雪，等你寄来。')).to_be_visible()
    page.get_by_role('link', name='创造我的雪花').click()
    expect(page.locator('[data-preview] svg')).to_be_visible()
    previews = set()
    for name in ('初雪', '冰晶', '星芒', '绒雪', '银霜', '冬梦', '花霰', '冰羽', '雪冠', '晶窗'):
        page.get_by_role('button', name=name, exact=True).click()
        previews.add(page.locator('[data-preview]').inner_html())
    assert len(previews) == 10
    for name in ('纯雪白', '冰川蓝', '星夜蓝', '梦幻紫', '暖冬金', '晨曦粉', '薄荷青'):
        button = page.get_by_role('button', name=name)
        button.click()
        expect(button).to_have_attribute('aria-pressed', 'true')
    ornaments = set()
    for name in ('无装饰', '星光', '光环', '冰晶粒子', '流光', '冰棱', '雪珠', '冬青', '月牙'):
        button = page.get_by_role('button', name=name)
        button.click()
        expect(button).to_have_attribute('aria-pressed', 'true')
        ornaments.add(page.locator('[data-preview] svg > g > g').last.inner_html())
    assert len(ornaments) == 9

    page.get_by_role('button', name='随机生成').click()
    snapshot = page.locator('[data-preview]').inner_html()
    page.reload()
    assert page.locator('[data-preview]').inner_html() == snapshot
    page.get_by_role('button', name='落进邮园').click()
    expect(page.get_by_text('你的雪花，正在落进邮园。')).to_be_visible()
    page.get_by_role('button', name='跳过动画').click()
    expect(page.get_by_text('雪花 No.0001')).to_be_visible()
    expect(page.locator('[data-count]')).to_have_text('1')
    page.get_by_role('link', name='去看我们的雪').click()
    page.get_by_role('button', name='找到我的雪花').click()
    expect(page.get_by_role('dialog')).to_be_visible()
    expect(page.locator('.mine-highlight')).to_be_visible()
    page.get_by_role('button', name='关闭作品详情').click()

    second, visitor, visitor_errors = new_page(browser, width=320)
    visitor.goto(server + '/#/gallery')
    expect(visitor.locator('[data-count]')).to_have_text('1')
    expect(visitor.locator('[data-hint]')).to_be_visible()
    visitor.get_by_role('button', name='雪花展览').click()
    expect(visitor.locator('.work-card')).to_have_count(1)
    visitor.get_by_role('button', name='随机浏览').click()
    expect(visitor.get_by_role('button', name='换一批雪花')).to_be_visible()
    visitor.locator('.work-card').click()
    expect(visitor.get_by_role('dialog')).to_be_visible()
    expect(visitor.get_by_text('北京时间', exact=False)).to_be_visible()
    assert visitor.evaluate('document.documentElement.scrollWidth === innerWidth')
    assert not errors and not visitor_errors
    first.close()
    second.close()


def test_lost_response_retries_same_submission(browser, server):
    context, page, errors = new_page(browser)
    page.goto(server + '/#/create')
    before = page.locator('[data-preview]').inner_html()
    requests = []
    saved_statuses = []

    def lose_first_response(route):
        requests.append(route.request.post_data_json['submission_id'])
        if len(requests) == 1:
            saved_statuses.append(route.fetch().status)
            route.abort()
        else:
            route.continue_()

    page.route('**/api/snowflakes', lose_first_response)
    page.get_by_role('button', name='落进邮园').click()
    playwright.expect(page.locator('[data-error]')).to_be_visible()
    assert page.locator('[data-preview]').inner_html() == before
    page.reload()
    assert page.locator('[data-preview]').inner_html() == before
    page.get_by_role('button', name='落进邮园').click()
    playwright.expect(page.get_by_text('你的雪花已落进邮园')).to_be_visible()
    assert saved_statuses == [201]
    assert len(set(requests)) == 1 and len(requests) == 2
    assert context.request.get(server + '/api/stats').json()['data']['total_snowflakes'] == 1
    page.get_by_role('link', name='再创造一片').click()
    page.get_by_role('button', name='落进邮园').click()
    playwright.expect(page.get_by_text('雪花 No.0002')).to_be_visible()
    assert requests[2] != requests[0]
    assert not errors
    context.close()


def test_custom_color_preview_and_saved_work(browser, server):
    context, page, errors = new_page(browser)
    page.goto(server + '/#/create')
    picker = page.get_by_label('自定义调色')
    picker.fill('#c75bda')
    expect = playwright.expect
    expect(page.locator('[data-preview] svg > g')).to_have_attribute('stroke', '#C75BDA')
    preset = page.get_by_role('button', name='冰川蓝')
    expect(preset).to_have_attribute('aria-pressed', 'false')
    preset.click()
    expect(page.locator('[data-preview] svg > g')).to_have_attribute('stroke', '#A8D8FF')
    picker.fill('#c75bda')
    page.get_by_role('button', name='晶窗', exact=True).click()
    page.get_by_role('button', name='月牙', exact=True).click()
    page.reload()
    expect(picker).to_have_value('#c75bda')
    page.get_by_role('button', name='落进邮园').click()
    expect(page.locator('.receipt-crystal svg > g')).to_have_attribute('stroke', '#C75BDA')
    page.get_by_role('link', name='去看我们的雪').click()
    page.get_by_role('button', name='找到我的雪花').click()
    dialog = page.get_by_role('dialog')
    expect(dialog).to_contain_text('自定义色 #C75BDA')
    expect(dialog).to_contain_text('晶窗')
    expect(dialog).to_contain_text('月牙')
    expect(dialog.locator('svg > g')).to_have_attribute('stroke', '#C75BDA')
    assert not errors
    context.close()


@pytest.mark.parametrize('width', [320, 390, 500, 1440])
def test_home_layout(browser, server, width):
    context, page, errors = new_page(browser, width)
    page.goto(server)
    playwright.expect(page.get_by_role('heading', name='雪落邮园')).to_be_visible()
    playwright.expect(page.locator('[data-count]')).to_have_text('0')
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    if width == 320:
        page.get_by_role('link', name='创造我的雪花').click()
        page.get_by_role('button', name='晶窗', exact=True).click()
        assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
        page.go_back()
        playwright.expect(page.get_by_role('heading', name='雪落邮园')).to_be_visible()
    assert not errors
    output = os.getenv('BROWSER_SCREENSHOTS')
    if output:
        directory = Path(output)
        directory.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=directory / f'home-{width}.png', full_page=True)
        if width in (390, 1440):
            page.get_by_role('link', name='创造我的雪花').click()
            page.screenshot(path=directory / f'creator-{width}.png', full_page=True)
    context.close()

