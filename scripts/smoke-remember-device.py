"""Built editor, persistence across actual Chromium process close/reopen.

Default synthetic loopback HTTPS fixture (CI). --origin uses the real local
backend only with explicit disposable-stand opt-in and synthetic credentials.
"""
import argparse
import importlib.util
import os
import ssl
import subprocess
import time
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

spec = importlib.util.spec_from_file_location('public_smoke', Path(__file__).with_name('smoke-build.py'))
public_smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(public_smoke)
COOKIE = '__Secure-logos-editor'
UID = public_smoke.UID


def check(origin, entry, login, password, mock):
    with sync_playwright() as pw, TemporaryDirectory(prefix='logos-remember-device-profile-') as profiles:
        for width in (320, 390, 1280):
            profile = Path(profiles) / str(width)
            posts = []
            external = []
            errors = []
            fake = 'logos_ed_' + 'a' * 64
            cookie_attrs = '; Path=/api/editor; Secure; HttpOnly; SameSite=Strict'
            state = {'active': False}

            def open_browser():
                ctx = pw.chromium.launch_persistent_context(
                    str(profile), viewport={'width': width, 'height': 850},
                    ignore_https_errors=True, headless=True,
                )
                def handle(route):
                    req = route.request
                    path = urlsplit(req.url).path
                    if not req.url.startswith(origin + '/'):
                        external.append(req.resource_type)
                        route.abort()
                        return
                    if path == '/api/editor/session/password' and req.method == 'POST':
                        posts.append(req.post_data_json)
                    if not mock or not path.startswith('/api/editor/'):
                        route.continue_()
                        return
                    def reply(data, status=200):
                        route.fulfill(status=status, json=data, headers={'Cache-Control': 'no-store'})
                    if path == '/api/editor/session/password' and req.method == 'POST':
                        state['active'] = True
                        age = 2592000 if req.post_data_json.get('remember') else 28800
                        route.fulfill(status=204, body='', headers={'Set-Cookie': f'{COOKIE}={fake}; Max-Age={age}'+cookie_attrs})
                    elif path == '/api/editor/session' and req.method == 'DELETE':
                        state['active'] = False
                        route.fulfill(status=204, body='', headers={'Set-Cookie': f'{COOKIE}=; Max-Age=0'+cookie_attrs})
                    elif not state['active'] or f'{COOKIE}={fake}' not in req.all_headers().get('cookie', ''):
                        reply({'detail': 'Вход необходим'}, 401)
                    elif path == '/api/editor/me':
                        reply({'uid': UID, 'role': 'author', 'permissions': ['read', 'write', 'create']})
                    elif path in ('/api/editor/materials', '/api/editor/drafts', '/api/editor/categories'):
                        reply({'items': [], 'next_before': None})
                    else:
                        reply({'items': [], 'next_before': None})
                ctx.route('**/*', handle)
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.on('pageerror', lambda exc: errors.append(str(exc)))
                page.goto(origin+entry, wait_until='domcontentloaded')
                return ctx, page

            def login_ui(page, remembered):
                checkbox = page.get_by_role('checkbox', name='Запомнить это устройство')
                expect(page.get_by_role('heading', name='Вход в редакцию')).to_be_visible()
                expect(checkbox).not_to_be_checked()
                if remembered:
                    checkbox.check()
                    expect(checkbox).to_be_checked()
                page.locator('#editor-login').fill(login)
                page.locator('#editor-password').fill(password)
                page.get_by_role('button', name='Войти', exact=True).click()
                expect(page.get_by_role('button', name='Выйти', exact=True)).to_be_visible()
                assert posts[-1] == {'login': login, 'password': password, **({'remember': True} if remembered else {})}
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')

            def cookie(ctx, remembered):
                active = next(c for c in ctx.cookies(origin+'/api/editor/me') if c['name']==COOKIE)
                assert active['httpOnly'] and active['secure'] and active['sameSite']=='Strict' and active['path']=='/api/editor'
                ttl = active['expires'] - time.time()
                target = 2592000 if remembered else 28800
                assert target-90 < ttl <= target+5, (width, ttl, remembered)
                return active['value']

            ctx, page = open_browser()
            checkbox = page.get_by_role('checkbox', name='Запомнить это устройство')
            expect(checkbox).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
            checkbox.check()
            page.get_by_role('button', name='Войти по ключу редактора').click()
            expect(checkbox).to_have_count(0)
            page.get_by_role('button', name='Войти по логину и паролю').click()
            expect(checkbox).not_to_be_checked()
            login_ui(page, False)
            cookie(ctx, False)
            page.get_by_role('button', name='Выйти', exact=True).click()
            expect(checkbox).not_to_be_checked()
            login_ui(page, True)
            token = cookie(ctx, True)
            stored = page.evaluate('JSON.stringify({local:{...localStorage},session:{...sessionStorage},cookie:document.cookie})')
            assert password not in stored and token not in stored
            ctx.close()  # Real process shutdown, not merely a page reload.

            ctx, page = open_browser()
            expect(page.get_by_role('button', name='Выйти', exact=True)).to_be_visible()
            assert cookie(ctx, True) == token and len(posts) == 2
            expect(page.get_by_role('heading', name='Вход в редакцию')).to_have_count(0)
            page.get_by_role('button', name='Выйти', exact=True).click()
            expect(page.get_by_role('heading', name='Вход в редакцию')).to_be_visible()
            assert not [c for c in ctx.cookies(origin+'/api/editor/me') if c['name']==COOKIE]
            ctx.close()

            ctx, page = open_browser()
            expect(page.get_by_role('heading', name='Вход в редакцию')).to_be_visible()
            expect(page.get_by_role('checkbox', name='Запомнить это устройство')).not_to_be_checked()
            assert len(posts)==2 and not external and not errors
            ctx.close()
            print(f'PASS width={width}: unchecked/opt-in request, cookie TTL+flags, real profile restart, logout persistence, no token/password in JS storage')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path)
    parser.add_argument('--port', type=int, default=19473)
    parser.add_argument('--origin')
    args = parser.parse_args()
    if args.origin:
        parsed = urlsplit(args.origin)
        assert os.getenv('LOGOS_EDITOR_SMOKE')=='1' and parsed.scheme=='https' and parsed.hostname=='127.0.0.1' and parsed.port
        check(args.origin, '/editor', os.environ['LOGOS_EDITOR_SMOKE_LOGIN'], os.environ['LOGOS_EDITOR_SMOKE_PASSWORD'], False)
        return
    dist = args.dist.resolve(strict=True)
    origin = f'https://127.0.0.1:{args.port}'
    entry = '/workspace-fixture'
    with TemporaryDirectory(prefix='logos-remember-fixture-') as work:
        cert, key = str(Path(work)/'cert.pem'), str(Path(work)/'key.pem')
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=127.0.0.1','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',key,'-out',cert], check=True, stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        handler = public_smoke.make_handler(dist, origin, [], editor_entry=entry)
        with ThreadingHTTPServer(('127.0.0.1',args.port),handler) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert,key)
            server.socket = tls.wrap_socket(server.socket,server_side=True)
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                check(origin,entry,'remember-fixture','stand-only-test-passphrase',True)
            finally:
                server.shutdown()
                thread.join()


if __name__ == '__main__':
    main()
