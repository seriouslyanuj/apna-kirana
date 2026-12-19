import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

import pytest
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
SEED = """
import json
import os
from pathlib import Path
from starlette.responses import Response
from app.db.models import GoogleIdentity, StoreSettings, User
from app.db.session import SessionLocal
from app.main import issue_session
from app.seed import seed_demo_products

with SessionLocal() as db:
    seed_demo_products(db)
    db.add(StoreSettings(id=1, serviceable_villages_json='["Rampur"]', delivery_fee_paise=2500,
                         minimum_order_paise=0, order_cutoff_time="23:59", closing_time="23:59", online_orders_enabled=True))
    shopkeeper = User(email="owner@example.com", role="shopkeeper", full_name="Test Shopkeeper")
    admin = User(email="admin@example.com", role="admin", full_name="Test Admin")
    candidate = User(email="candidate@example.com", full_name="Candidate")
    db.add_all((shopkeeper, admin, candidate))
    db.flush()
    db.add(GoogleIdentity(user_id=candidate.id, subject="browser-test-candidate"))
    credentials = {}
    for user in (shopkeeper, admin):
        response = Response()
        issue_session(user, db, response)
        credentials[user.role] = dict(value.decode().split(";", 1)[0].split("=", 1) for name, value in response.raw_headers if name == b"set-cookie")
    Path(os.environ['APNA_E2E_SESSIONS_FILE']).write_text(json.dumps(credentials))
"""


def free_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def wait_for_page(url, process, log):
    deadline = monotonic() + 20
    while monotonic() < deadline and process.poll() is None:
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError):
            sleep(0.15)
    pytest.fail(f'{url} did not start.\n{log.read_text(encoding="utf-8", errors="replace")}')


@pytest.fixture(scope='session')
def app(tmp_path_factory):
    directory = tmp_path_factory.mktemp('apna_ui')
    sessions_file = directory / 'staff-sessions.json'
    backend_port, frontend_port = free_port(), free_port()
    while frontend_port == backend_port:
        frontend_port = free_port()
    backend_url = f'http://127.0.0.1:{backend_port}'
    frontend_url = f'http://127.0.0.1:{frontend_port}'
    env = {
        **os.environ, 'DATABASE_URL': 'sqlite:///' + (directory / 'shop.db').as_posix(), 'APP_ENV': 'development',
        'DEV_LOGIN_ENABLED': 'true', 'GOOGLE_CLIENT_ID': '', 'GOOGLE_CLIENT_SECRET': '', 'SMTP_HOST': '', 'FRONTEND_URL': frontend_url,
        'APP_BASE_URL': backend_url, 'LOCAL_UPLOAD_DIRECTORY': str(directory / 'images'), 'APNA_VITE_API_TARGET': backend_url, 'EMAIL_NOTIFICATIONS_ENABLED': 'false',
        'VITE_APNA_MAP_TILE_URL': '/test-map/{z}/{x}/{y}.png', 'APNA_VITE_CACHE_DIR': str(directory / 'vite-cache'),
        'PYTHONUTF8': '1', 'APNA_E2E_SESSIONS_FILE': str(sessions_file),
    }
    subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd=ROOT / 'backend', env=env, check=True)
    subprocess.run([sys.executable, '-c', SEED], cwd=ROOT / 'backend', env=env, check=True)
    processes = []
    try:
        commands = [
            ([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(backend_port)], 'backend', backend_url + '/api/v1/ready'),
            (['node', 'node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', str(frontend_port), '--strictPort'], 'frontend', frontend_url),
        ]
        for command, folder, probe in commands:
            log = directory / f'{folder}.log'
            with log.open('wb') as output:
                process = subprocess.Popen(command, cwd=ROOT / folder, env=env, stdout=output, stderr=subprocess.STDOUT)
            processes.append(process)
            wait_for_page(probe, process, log)
        sessions = {
            role: [{'name': name, 'value': value, 'url': frontend_url, 'httpOnly': name == 'ak_session', 'sameSite': 'Lax'} for name, value in cookies.items()]
            for role, cookies in json.loads(sessions_file.read_text()).items()
        }
        yield frontend_url, sessions
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


@pytest.fixture(scope='session')
def browser():
    with sync_playwright() as playwright:
        chrome = os.getenv('APNA_BROWSER_EXECUTABLE')
        browser = playwright.chromium.launch(executable_path=chrome)
        yield browser
        browser.close()


def english_context(browser, **options):
    context = browser.new_context(**options)
    context.add_init_script("if (!localStorage.getItem('locale')) localStorage.setItem('locale', 'en')")
    return context


def test_header_accessibility_and_image_fallback(app, browser):
    url, _ = app
    with english_context(browser, viewport={'width': 1440, 'height': 900}) as context:
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.route('**/uploads/**', lambda route: route.fulfill(status=404))
        demo = {'id': 1000, 'slug': 'broken-fixture', 'name_en': 'Fixture rice', 'name_hi': 'टेस्ट चावल', 'pack_size': '1', 'unit': 'kg', 'price_paise': 4200, 'stock': 6, 'image_url': '/uploads/missing.webp'}
        page.route(lambda address: address.split('?')[0].endswith('/api/v1/products'), lambda route: route.fulfill(json=[demo]))
        page.route('**/api/v1/products/broken-fixture', lambda route: route.fulfill(json=demo))
        page.goto(url, wait_until='domcontentloaded')
        expect(page).to_have_title('Apna Kirana')
        assert page.request.get(url + '/apna-kirana.png').ok
        expect(page.locator('.category-art .category-illustration').first).to_be_visible()
        assert page.request.get(url + '/category-illustrations.jpg').ok
        expect(page.get_by_role('link', name='Cart, 0 items')).to_be_visible()
        expect(page.get_by_role('button', name='Account').locator('svg')).to_be_visible()
        account = page.get_by_role('button', name='Account')
        account.hover()
        expect(page.locator('.account-panel').get_by_role('link', name='Login')).to_be_visible()
        page.mouse.move(0, 450)
        expect(page.locator('.account-panel')).to_be_hidden()
        account.focus()
        page.keyboard.press('Enter')
        page.keyboard.press('Tab')
        expect(page.locator('.account-panel').get_by_role('link', name='Login')).to_be_focused()
        page.keyboard.press('Escape')
        expect(account).to_be_focused()
        page.keyboard.press('Tab')
        expect(page.get_by_role('textbox', name='Search products')).to_be_focused()
        expect(page.locator('.search-wrap')).to_have_css('outline-width', '2px')
        expect(page.locator('.product-image .product-placeholder')).to_be_visible()
        page.locator('.product-image').click()
        expect(page.locator('.product-detail-image .product-placeholder')).to_be_visible()
        page.goto(url + '/categories/spices', wait_until='domcontentloaded')
        expect(page.locator('.product-image .product-placeholder')).to_be_visible()
        page.goto(url + '/categories', wait_until='domcontentloaded')
        page.get_by_role('button', name='Account').focus()
        page.keyboard.press('Tab')
        expect(page.get_by_role('textbox', name='Search categories')).to_be_focused()
        expect(page.locator('.search-wrap')).to_have_css('outline-width', '2px')
        assert not errors


@pytest.mark.parametrize('viewport', [{'width': 640, 'height': 320}, {'width': 320, 'height': 640}])
def test_account_touch_targets_language_and_sign_out(app, browser, viewport):
    url, _ = app
    profile = {'name': 'परीक्षण ग्राहक ' * 8, 'email': 'audit.' + 'a' * 50 + '@example.com', 'phone': '+919876540001', 'phone_verified': False, 'role': 'customer'}
    with english_context(browser, viewport=viewport, is_mobile=True, has_touch=True) as context:
        page = context.new_page()
        signed_in = True

        def show_profile(route):
            route.fulfill(status=200 if signed_in else 401, json=profile if signed_in else {'detail': 'Login required'})

        def sign_out(route):
            nonlocal signed_in
            signed_in = False
            route.fulfill(json={'message': 'Logged out'})

        page.route('**/api/v1/auth/me', show_profile)
        page.route('**/api/v1/auth/logout', sign_out)
        page.route('**/api/v1/users/me/addresses', lambda route: route.fulfill(json=[]))
        page.goto(url + '/account', wait_until='domcontentloaded')
        language = page.get_by_role('button', name='Change language')
        assert language.bounding_box()['height'] >= 44
        language.tap()
        expect(page.locator('html')).to_have_attribute('lang', 'hi')
        navigation = page.get_by_role('navigation', name='मुख्य नेविगेशन')
        assert navigation.get_by_role('link').count() == 5
        page.get_by_role('button', name='खाता', exact=True).tap()
        panel = page.locator('.account-panel')
        expect(panel.get_by_text(profile['email'], exact=True)).to_be_visible()
        expect(panel.get_by_text('सत्यापित नहीं', exact=False)).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth') == viewport['width']
        button = panel.get_by_role('button', name='साइन आउट करें')
        button.scroll_into_view_if_needed()
        assert button.evaluate('el => { const r = el.getBoundingClientRect(); return el.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)) }')
        button.tap()
        expect(page).to_have_url(url + '/')
        expect(page.get_by_text(profile['email'], exact=True)).to_have_count(0)
        page.goto(url + '/account', wait_until='domcontentloaded')
        expect(page).to_have_url(url + '/login')


def test_email_code_screen(app, browser):
    url, _ = app
    with english_context(browser, viewport={'width': 768, 'height': 1024}, has_touch=True) as context:
        page = context.new_page()
        verified = False

        def verify(route):
            nonlocal verified
            verified = route.request.post_data_json['code'] == '123456'
            route.fulfill(status=200 if verified else 400, json={'role': 'customer'} if verified else {'detail': 'Invalid code'})

        page.route('**/api/v1/auth/providers', lambda route: route.fulfill(json={'email': True, 'google': True, 'development': False}))
        page.route('**/api/v1/auth/email/start', lambda route: route.fulfill(status=202, json={'accepted': True}))
        page.route('**/api/v1/auth/email/verify', verify)
        page.route('**/api/v1/auth/me', lambda route: route.fulfill(status=200 if verified else 401, json={'name': 'Email Test Customer', 'role': 'customer'} if verified else {'detail': 'Login required'}))
        page.route('**/api/v1/users/me/addresses', lambda route: route.fulfill(json=[]))
        page.goto(url + '/login', wait_until='domcontentloaded')
        expect(page.get_by_role('button', name='Sign in with Google')).to_be_visible()
        page.get_by_label('Email', exact=True).fill('ui@example.com')
        page.get_by_role('button', name='Send email code').click()
        page.get_by_label('Six-digit email code').fill('123455')
        page.get_by_role('button', name='Verify code').click()
        expect(page.get_by_role('alert')).to_contain_text('invalid or has expired')
        page.get_by_label('Six-digit email code').fill('123456')
        page.get_by_role('button', name='Verify code').click()
        expect(page).to_have_url(url + '/account')
        expect(page.get_by_role('main').get_by_text('Email Test Customer')).to_be_visible()


def test_owner_stock_upload_customer_review_and_refund(app, browser):
    url, sessions = app
    cookies = sessions['shopkeeper']
    with english_context(browser, viewport={'width': 430, 'height': 900}, is_mobile=True, has_touch=True) as owner:
        owner.add_cookies(cookies)
        page = owner.new_page()
        page.set_default_timeout(6000)
        page.goto(url + '/shopkeeper', wait_until='domcontentloaded')
        page.get_by_role('link', name='Products', exact=True).click()
        page.get_by_role('button', name='Add product', exact=True).click()
        page.get_by_label('English name').fill('Browser test rice')
        page.get_by_label('Hindi name').fill('टेस्ट चावल')
        page.get_by_label('Category').select_option(index=1)
        page.get_by_label('Pack size').fill('1')
        page.get_by_label('Unit').select_option('kg')
        page.get_by_label('Selling price (₹)', exact=True).fill('80.50')
        page.get_by_label('Physical stock').fill('20')
        photo = page.screenshot(clip={'x': 0, 'y': 0, 'width': 80, 'height': 80})
        assert photo.startswith(b'\x89PNG')
        page.get_by_label('Choose a file').set_input_files({'name': 'fixture.png', 'mimeType': 'image/png', 'buffer': photo})
        page.get_by_label('Status').select_option('published')
        page.get_by_role('button', name='Save', exact=True).click()
        expect(page.get_by_text('Saved.', exact=True)).to_be_visible()
        page.get_by_role('link', name='Inventory').click()
        product = page.locator('.admin-row').filter(has_text='Browser test rice')
        expect(product).to_contain_text('Physical stock 20')
        product.get_by_role('button', name='Record stock movement').click()
        page.get_by_label('Quantity', exact=True).fill('2')
        page.get_by_role('button', name='Save', exact=True).click()
        expect(product).to_contain_text('Available 22')
        product.get_by_role('button', name='Record stock movement').click()
        page.get_by_label('Reason').select_option('sale')
        page.get_by_label('Quantity', exact=True).fill('1')
        page.get_by_role('button', name='Save', exact=True).click()
        expect(product).to_contain_text('Available 21')

        with english_context(browser, viewport={'width': 1440, 'height': 900}) as shopper:
            view = shopper.new_page()
            view.set_default_timeout(6000)
            view.add_init_script("Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: (_, denied) => denied({ code: 1 }) } })")
            view.route('**/test-map/**', lambda route: route.fulfill(content_type='image/png', body=photo))
            view.goto(url, wait_until='domcontentloaded')
            card = view.locator('.product-card').filter(has_text='Browser test rice')
            expect(card.locator('img')).to_be_visible()
            card.get_by_role('button', name='Add', exact=True).click()
            view.get_by_role('link', name='Cart, 1 item').click()
            view.get_by_role('button', name='Increase Browser test rice').click()
            expect(view.get_by_role('link', name='Cart, 2 items')).to_be_visible()
            view.get_by_role('link', name='Checkout', exact=True).click()
            view.get_by_label('Email').fill('shopper@example.com')
            view.get_by_role('button', name='Local test login').click()
            expect(view.get_by_role('link', name='Cart, 2 items')).to_be_visible()
            view.get_by_label('Mobile number').fill('9876540001')
            view.get_by_label('Village').fill('Rampur')
            view.get_by_label('Nearby landmark').fill('School')
            view.get_by_label('PIN code').fill('123456')
            view.get_by_role('button', name='Add my location').click()
            expect(view.get_by_text('Location is unavailable.', exact=False)).to_be_visible()
            view.get_by_role('button', name='Choose a point on the map').click()
            view.locator('.address-map').click(position={'x': 150, 'y': 120})
            expect(view.get_by_role('button', name='Remove location')).to_be_visible()
            view.get_by_role('button', name='Close map').click()
            view.get_by_role('button', name='Review order').click()
            expect(view.get_by_role('heading', name='Review order')).to_be_visible()
            expect(view.get_by_text('₹186.00')).to_be_visible()
            assert not view.request.get(url + '/api/v1/orders').json()

            def lose_placement_response(route):
                assert route.fetch().ok
                route.abort()

            view.route('**/api/v1/checkout/place-order', lose_placement_response, times=1)
            view.get_by_role('button', name='Place order').click()
            expect(view.get_by_role('alert')).to_contain_text('could not confirm')
            view.reload(wait_until='domcontentloaded')
            view.get_by_role('button', name='Try again').click()
            view.get_by_role('link', name='Order receipt').click()
            expect(view.get_by_role('heading', name='Order receipt')).to_be_visible()
            expect(view.get_by_text('School', exact=False)).to_be_visible()
            expect(view.get_by_text('₹186.00')).to_be_visible()
            assert len(view.request.get(url + '/api/v1/orders').json()) == 1

        page.get_by_role('link', name='Orders', exact=True).click()
        page.on('dialog', lambda dialog: dialog.accept())
        page.get_by_role('button', name='Record collection').click()
        page.get_by_label('Amount (₹)', exact=True).fill('10.00')
        page.get_by_label('Payment method').select_option('upi')
        page.get_by_role('button', name='Save', exact=True).click()
        expect(page.get_by_text('Partially paid', exact=False)).to_be_visible()
        page.get_by_role('button', name='Record refund').click()
        page.get_by_label('Original payment').select_option(index=1)
        page.get_by_label('Amount (₹)', exact=True).fill('2.00')
        page.get_by_label('Reason', exact=True).fill('Price correction')
        page.get_by_role('button', name='Prepare refund').click()
        page.get_by_role('button', name='Confirm payout').click()
        expect(page.get_by_text('Partially refunded', exact=False)).to_be_visible()
        expect(page.locator('.admin-row')).to_contain_text('Placed')
        expect(page.locator('.admin-row')).to_contain_text('Outstanding ₹176.00')

        for status in ['Confirmed', 'Packing', 'Ready for delivery']:
            page.get_by_role('button', name=status, exact=True).click()
        expect(page.locator('.admin-row')).to_contain_text('Ready for delivery')
        csrf = next(cookie['value'] for cookie in cookies if cookie['name'] == 'ak_csrf')
        assert page.request.patch(url + '/api/v1/shopkeeper/settings', headers={'X-CSRF-Token': csrf}, data={'closing_time': '00:00'}).ok
        page.get_by_role('link', name='Delivery', exact=True).click()
        page.get_by_role('button', name='Create batch from packed orders').click()
        expect(page.get_by_role('heading', name='Picking list', exact=False)).to_be_visible()
        expect(page.locator('.picking-list')).to_contain_text('2 ×')
        page.get_by_role('button', name='Start delivery').click()
        page.get_by_role('button', name='Dispatch stop').click()
        page.get_by_role('button', name='Mark delivered').click()
        page.get_by_role('button', name='Close batch').click()
        expect(page.get_by_role('button', name='Close batch')).to_have_count(0)
        page.get_by_role('link', name='Inventory', exact=True).click()
        expect(page.locator('.admin-row').filter(has_text='Browser test rice')).to_contain_text('Physical stock 19')
        page.get_by_role('link', name='Daily cash and UPI reconciliation', exact=True).click()
        expect(page.get_by_text('Received ₹10.00', exact=True)).to_be_visible()
        expect(page.get_by_text('Refunded ₹2.00', exact=True)).to_be_visible()

    with english_context(browser, viewport={'width': 1440, 'height': 900}) as admin:
        admin.add_cookies(sessions['admin'])
        review = admin.new_page()
        review.goto(url + '/admin/refunds', wait_until='domcontentloaded')
        expect(review.get_by_role('heading', name='Refund review')).to_be_visible()
        expect(review.get_by_text('Reason · Price correction', exact=True)).to_be_visible()
        review.get_by_role('link', name='Today’s collections').click()
        expect(review.get_by_text('Received · ₹10.00', exact=True)).to_be_visible()


def test_admin_manages_staff_without_shopkeeper_access(app, browser):
    url, sessions = app
    with english_context(browser, viewport={'width': 1440, 'height': 900}) as context:
        context.add_cookies(sessions['admin'])
        page = context.new_page()
        page.goto(url + '/admin', wait_until='domcontentloaded')
        page.on('dialog', lambda dialog: dialog.accept())
        candidate = 'candidate@example.com'
        page.get_by_label('Verified Google account email').fill(candidate)
        page.get_by_role('button', name='Grant shopkeeper access').click()
        expect(page.get_by_role('status').filter(has_text='Shopkeeper access granted')).to_be_visible()
        assert page.request.get(url + '/api/v1/shopkeeper/products').status == 403
        assert page.request.get(url + '/api/v1/admin/products').status == 403
        page.get_by_role('button', name='Remove shopkeeper access · ' + candidate).click()
        expect(page.get_by_role('status').filter(has_text='Shopkeeper access removed')).to_be_visible()
        events = page.request.get(url + '/api/v1/admin/audit').json()
        assert [(event['event'], event['subject']) for event in events[:2]] == [
            ('SHOPKEEPER_REVOKED', candidate), ('SHOPKEEPER_GRANTED', candidate),
        ]
