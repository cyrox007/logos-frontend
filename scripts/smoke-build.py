"""Browser smoke of a real built Logos SPA, on a private synthetic HTTPS origin.

The API fixture only provides public content and returns 401 for editorial
reads; authenticated runtime contracts belong to logos-backend's own stand.
No production URL, credentials, data, or cross-repository checkout is needed.
"""
import argparse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


API = "/api/public/v1/sites/logos"
CONTRACT = "jsint-public-v1"
SITE = {"key": "logos", "name": "Логос — синтетический стенд"}
CATEGORY = {
    "id": "00000000-0000-4000-8000-000000000001",
    "site_id": "00000000-0000-4000-8000-000000000002",
    "slug": "samples", "parent_id": None, "title": "Стендовая рубрика",
    "description": "Синтетическое содержимое",
}
UID = "00000000-0000-4000-8000-000000000003"
STAMP = "2026-01-01T00:00:00+00:00"
CARD = {
    "id": UID, "slug": "sample", "title": "Стендовый материал",
    "source_type": "article", "excerpt": "Синтетический текст",
    "category": CATEGORY, "created_at": STAMP, "updated_at": STAMP,
    "published_at": STAMP,
}
BODY = "<p>Синтетический текст для проверки маршрута чтения.</p>"
SECONDARY={**CATEGORY,"id":"00000000-0000-4000-8000-000000000021","slug":"theology","title":"Практическое богословие"}
SOURCE_ID="00000000-0000-4000-8000-000000000022"
WORK_ID="00000000-0000-4000-8000-000000000023"
SOURCE={"id":SOURCE_ID,"description":"Стендовый источник","work_title":"Труд для стенда","edition":"Учебное издание","url":"","archive_reference":""}
WORK={"id":WORK_ID,"title":"Синтетическое произведение","kind":"game","year":None,"genre":"","creators":"","characters":"","questions":"Учебный вопрос"}
TARGET={"id":UID,"slug":"sample","title":CARD["title"],"category_slug":"samples"}
PROJECTS=[{"slug":"culture","title":"Богословие и современная культура","description":"Длинное название и проверка мобильной верстки","kind":"project","sort_order":1},{"slug":"parish","title":"Приход в информационном пространстве","description":"Пособие для стенда","kind":"course","sort_order":2}]
CONTEXT={"works":[WORK],"spoiler_warning":True,"scripture":[{"reference":"Матфей 6:9–13","translation":"","source_id":None,"verified":False,"excerpt":""},{"reference":"Лука 1:1","translation":"Стенд","source_id":SOURCE_ID,"verified":True,"excerpt":"Синтетический текст стенда — не цитата"}],"patristic":[{"source_id":SOURCE_ID,"locator":"Глава 2, с. 7","mode":"paraphrase"}],"attachments":[{"asset_id":"00000000-0000-4000-8000-000000000024","name":"Памятка.pdf","description":"Приложение для стенда","mime_type":"application/pdf","size_bytes":1024}]}



def fixture(path, origin):
    if path == API + "/categories":
        return {"site": SITE, "items": [CATEGORY,SECONDARY]}
    if path == API + "/categories/theology":
        return {"site":SITE,"item":SECONDARY}
    if path == API + "/categories/samples":
        return {"site": SITE, "item": {**CATEGORY, "seo_title": None, "seo_description": None}}
    if path == API + "/settings":
        return {"settings": {"site_name": SITE["name"], "home_latest_limit": 6, "featured_materials": []}}
    if path == API + "/bootstrap":
        return {"site": {**SITE, "base_url": origin}, "contract": CONTRACT,
                "categories": [CATEGORY,SECONDARY], "latest_publications": [CARD],"collections":PROJECTS}
    if path == API + "/publications":
        return {"site": SITE, "items": [CARD],
                "pagination": {"limit": 20, "offset": 0, "total": 1}}
    if path == API + "/publications/sample":
        return {"site": SITE, "item": {**CARD, "categories":[CATEGORY,SECONDARY],"content": BODY,"data":{"schema":"logos.article","version":1,"data":{"authors":[],"bibliography":[SOURCE],"keywords":[],"classification":{"publication_type":{"name":"Инструкция"},"origin":"archive","origin_source_id":SOURCE_ID,"checked_on":"2026-01-01"}}},"reading_context":CONTEXT,"collections":[{**PROJECTS[1],"previous":None,"next":None}]}}
    if path==API+'/publications/no-primary':
        return {'site':SITE,'item':{**CARD,'slug':'no-primary','title':'Материал дополнительной рубрики','category':None,'categories':[SECONDARY],'content':BODY}}
    if path in [API+"/collections/culture",API+"/collections/parish"]:
        row=next(row for row in PROJECTS if path.endswith('/'+row['slug']))
        return {"site":SITE,"item":{**row,"sections":[{"title":"Главы","items":[TARGET]}]}}
    if path==API+'/scripture-books':return {"items":[{"name":"Матфей","chapters":28},{"name":"Лука","chapters":24}]}
    if path==API+'/sources':return {"site":SITE,"items":[SOURCE],"pagination":{"limit":24,"offset":0,"total":1}}
    if path==API+'/sources/'+SOURCE_ID:return {"site":SITE,"item":SOURCE,"items":[CARD],"pagination":{"limit":24,"offset":0,"total":1}}
    if path==API+'/works/'+WORK_ID:return {"site":SITE,"item":WORK,"items":[CARD],"pagination":{"limit":24,"offset":0,"total":1}}
    return None


def make_handler(dist, origin, observed, editor_entry=None):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(dist), **kwargs)

        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            path = urlsplit(self.path).path
            if path.startswith("/api/"):
                observed.append((self.command, path))
                payload = fixture(path, origin)
                status = 200 if payload is not None else 401 if path.startswith("/api/editor/") else 404
                body = json.dumps(payload if payload is not None else {"detail": "Fixture denied"},
                                  ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                if path.startswith(API + "/"):
                    self.send_header("X-JSInt-Public-API", CONTRACT)
                self.end_headers()
                self.wfile.write(body)
                return
            # Optional hosted-shell fixture: only actual configured editor HTML gets its
            # entry metadata. An old/unknown editor URL renders a disabled marker and 404.
            if editor_entry is not None and not Path(path).suffix:
                root = editor_entry.rstrip('/')
                allowed = path.rstrip('/') in (root, root+'/settings', root+'/categories', root+'/collections') or (
                    path.startswith(root+'/drafts/') and len(path.rstrip('/').split('/')) == 4)
                editor_like = path == '/editor' or path.startswith('/editor/') or path.startswith(root+'/') or path == root
                status = 200 if allowed or not editor_like else 404
                marker = root if allowed else ''
                html = (Path(dist)/'index.html').read_text(encoding='utf-8').replace('</head>',
                    '<meta name="logos-editor-entry-path" content="'+marker+'"></head>', 1)
                body = html.encode(); self.send_response(status)
                self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(body)))
                self.end_headers(); self.wfile.write(body); return
            # SPA fallback only for extensionless frontend URLs, not missing assets.
            target = Path(self.translate_path(path))
            if not target.is_file() and not Path(path).suffix:
                self.path = "/index.html"
            return super().do_GET()

        def do_POST(self):
            # This frontend fixture never grants or mutates editorial state.
            observed.append((self.command, urlsplit(self.path).path))
            self.send_error(405)

    return Handler


def check_browser(origin, http_origin, editor, observed):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for width in (390, 1280):
                # Trust exception is confined to this disposable self-signed fixture,
                # never a real domain. No requests can leave the declared loopback stand.
                context = browser.new_context(viewport={"width": width, "height": 900},
                                              ignore_https_errors=True,
                                              reduced_motion="reduce")
                external = []
                errors = []
                def allow(route):
                    url = route.request.url
                    if url.startswith(origin + "/") or (http_origin and url.startswith(http_origin + "/")):
                        route.continue_()
                    else:
                        external.append(urlsplit(url).netloc)
                        route.abort()
                context.route("**/*", allow)
                page = context.new_page()
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                before = len(observed)
                try:
                    page.goto(origin + "/", wait_until="domcontentloaded")
                    assert page.evaluate("window.isSecureContext && location.protocol === 'https:'")
                    expect(page.get_by_text(CATEGORY["title"], exact=True).first).to_be_visible()
                    expect(page.locator('a[href^="/editor"]')).to_have_count(0)
                    for project in PROJECTS:
                        expect(page.get_by_role('link',name=project['title'],exact=True)).to_be_visible()
                    expect(page.get_by_label('Поиск по архиву')).to_be_visible()
                    page.get_by_role('link',name=PROJECTS[1]['title'],exact=True).click()
                    expect(page.get_by_role('heading',name=PROJECTS[1]['title'],exact=True)).to_be_visible()
                    expect(page.get_by_role('link',name='Скачать пособие (PDF)')).to_be_visible()
                    expect(page.get_by_role('link',name=CARD['title'],exact=True)).to_have_attribute('href','/catalog/samples/sample')
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                    page.get_by_role('link',name=CARD['title'],exact=True).click()
                    expect(page.get_by_text('Внимание: материал содержит спойлеры.',exact=True)).to_be_visible()
                    expect(page.get_by_text('Источник происхождения',exact=True)).to_be_visible()
                    expect(page.get_by_text('Матфей 6:9–13',exact=True)).to_be_visible()
                    excerpt=page.get_by_text('Синтетический текст стенда — не цитата',exact=True)
                    expect(excerpt).to_be_hidden()
                    summary=page.locator('summary').filter(has_text='Лука 1:1')
                    summary.focus();summary.press('Enter');expect(excerpt).to_be_visible()
                    expect(page.get_by_role('link',name='Памятка.pdf')).to_have_attribute('download','')
                    page.get_by_role('link',name=WORK['title'],exact=True).click()
                    expect(page.get_by_role('heading',name=WORK['title'],exact=True)).to_be_visible()
                    page.goto(origin+'/catalog/materials/no-primary',wait_until='domcontentloaded')
                    expect(page.get_by_role('heading',name='Материал дополнительной рубрики',exact=True)).to_be_visible()
                    expect(page.get_by_role('link',name=SECONDARY['title'],exact=True)).to_have_attribute('href','/catalog/theology')
                    page.goto(origin+'/sources',wait_until='domcontentloaded')
                    expect(page.get_by_role('link',name=SOURCE['work_title'],exact=True)).to_be_visible()
                    page.get_by_role('link',name=SOURCE['work_title'],exact=True).click()
                    expect(page.get_by_role('heading',name=SOURCE['work_title'],exact=True)).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                    page.goto(origin + "/catalog", wait_until="domcontentloaded")
                    expect(page.get_by_role("heading", name="Каталог знаний", exact=True)).to_be_visible()
                    expect(page.get_by_text(CATEGORY["title"], exact=True).first).to_be_visible()
                    page.goto(origin + "/catalog/samples", wait_until="domcontentloaded")
                    expect(page.get_by_role("heading", name=CATEGORY["title"], exact=True)).to_be_visible()
                    expect(page.get_by_text(CARD["title"], exact=True).first).to_be_visible()
                    for path in ("/catalog/samples/sample", "/lecture/samples/sample"):
                        page.goto(origin + path, wait_until="domcontentloaded")
                        expect(page.get_by_role("heading", name=CARD["title"], exact=True)).to_be_visible()
                        expect(page.get_by_text("Синтетический текст для проверки маршрута чтения.",
                                                exact=True)).to_be_visible()
                        assert urlsplit(page.url).path == "/catalog/samples/sample"
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                    public_requests = {(method, path) for method, path in observed[before:]}
                    assert all(("GET", API + part) in public_requests for part in
                               ("/categories", "/categories/samples", "/settings", "/bootstrap", "/publications", "/publications/sample"))
                    assert not any(path.startswith("/api/editor/") for _, path in public_requests)
                    editor_requests = len(observed)
                    for path in ("/editor", "/editor/drafts/" + UID):
                        page.goto(origin + path, wait_until="domcontentloaded")
                        if editor:
                            expect(page.get_by_role("heading", name="Вход в редакцию", exact=True)).to_be_visible()
                            assert urlsplit(page.url).path == path
                            expect(page.locator('meta[name="robots"][content="noindex, nofollow"]')).to_have_count(1)
                            expect(page.locator("#editor-login")).to_be_visible()
                            expect(page.locator("#editor-password")).to_be_visible()
                            assert not page.locator('a[href^="/catalog/"]').count()
                        else:
                            # L12 intentionally preserves the invalid URL and displays 404 UI,
                            # instead of redirecting a missing editor route to the home page.
                            expect(page.get_by_role("heading", name="Страница не найдена", exact=True)).to_be_visible()
                            assert urlsplit(page.url).path == path
                            expect(page.locator('meta[name="robots"][content="noindex, nofollow"]')).to_have_count(1)
                            expect(page.locator(".draft-workspace")).to_have_count(0)
                            expect(page.locator("#editor-login")).to_have_count(0)
                    editorial = [(method, path) for method, path in observed[editor_requests:]
                                 if path.startswith("/api/editor/")]
                    if editor:
                        assert ("GET", "/api/editor/materials") in editorial
                        assert ("GET", "/api/editor/drafts/" + UID) in editorial
                        assert all(method == "GET" for method, _ in editorial)
                        assert http_origin
                        before_http = len(observed)
                        page.goto(http_origin + "/editor", wait_until="domcontentloaded")
                        expect(page.get_by_text("Редактор недоступен", exact=True)).to_be_visible()
                        assert not any(path.startswith("/api/editor/") for _, path in observed[before_http:])
                    else:
                        assert not editorial
                    assert not errors, errors
                    assert not external, external
                    print(f"PASS editor={int(editor)} width={width}: public catalog/legacy routes, "
                          f"editor {'HTTPS gate + anonymous login + noindex' if editor else 'absent/no API requests'}")
                finally:
                    context.close()
        finally:
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--editor", required=True, choices=("0", "1"))
    parser.add_argument("--port", type=int, default=19473)
    args = parser.parse_args()
    dist = args.dist.resolve(strict=True)
    if not (dist / "index.html").is_file() or not 1024 <= args.port <= 65534:
        parser.error("A real built dist directory and unprivileged loopback port are required.")
    origin = f"https://127.0.0.1:{args.port}"
    observed = []
    with TemporaryDirectory(prefix="logos-build-smoke-") as work:
        cert, key = str(Path(work) / "cert.pem"), str(Path(work) / "key.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", key, "-out", cert], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        handler = make_handler(dist, origin, observed)
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert, key)
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            https_thread = Thread(target=server.serve_forever)
            https_thread.start()
            try:
                if args.editor == "1":
                    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as http:
                        http_thread = Thread(target=http.serve_forever)
                        http_thread.start()
                        try:
                            check_browser(origin, f"http://127.0.0.1:{http.server_port}", True, observed)
                        finally:
                            http.shutdown()
                            http_thread.join()
                else:
                    check_browser(origin, None, False, observed)
            finally:
                server.shutdown()
                https_thread.join()


if __name__ == "__main__":
    main()
