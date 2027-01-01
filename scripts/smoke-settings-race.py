"""Actual built Settings page: deterministic delayed GET/PUT regression (R01).

All responses are synthetic and local. No production endpoint, credentials or data.
The fixture deliberately releases reads and writes in reverse order.
"""
import argparse
from copy import deepcopy
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import subprocess
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
from time import monotonic
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class Gate:
    def __init__(self):
        self.started = Event()
        self.release = Event()


class Fixture:
    def __init__(self):
        self.lock = Lock()
        self.gates = {}
        self.writes = []
        self.read_overrides = {}
        self.rows = {
            "a": self.item("a", "О проекте", "Текст A", 3),
            "b": self.item("b", "Контакты", "Текст B", 7),
        }

    @staticmethod
    def item(slug, title, text, version):
        return {"slug": slug, "title": title, "seo_title": "", "seo_description": "",
                "paragraphs": [text], "is_published": False, "version": version}

    def delay(self, method, slug):
        gate = Gate()
        with self.lock:
            self.gates[(method, slug)] = gate
        return gate

    def wait(self, method, slug):
        with self.lock:
            gate = self.gates.pop((method, slug), None)
        if gate:
            gate.started.set()
            if not gate.release.wait(15):
                raise TimeoutError("Synthetic gate was not released")

    def snapshot(self):
        with self.lock:
            return deepcopy(self.writes)


def handler_class(dist, fixture):
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(dist), **kwargs)

        def log_message(self, fmt, *args):
            pass

        def respond(self, obj, status=200, public=False):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if public:
                self.send_header("X-JSInt-Public-API", "jsint-public-v1")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/api/editor/settings":
                return self.respond({"version": 1, "values": {
                    "site_name": "Логос — стенд", "wordmark": "Логос",
                    "seo_title": "Логос", "menu": None, "footer_menu": None,
                    "home_latest_limit": 6, "home_featured_ids": [],
                    "editorial_review_required": False
                }})
            if path == "/api/editor/pages":
                with fixture.lock:
                    rows = [{"slug": row["slug"], "title": row["title"]} for row in fixture.rows.values()]
                return self.respond({"items": rows})
            if path.startswith("/api/editor/pages/"):
                slug = path.rsplit("/", 1)[-1]
                with fixture.lock:
                    item = deepcopy(fixture.read_overrides.pop(slug, fixture.rows.get(slug)))
                fixture.wait("GET", slug)
                return self.respond({"item": item}, 200 if item else 404)
            if path == "/api/public/v1/sites/logos/settings":
                return self.respond({"settings": {"site_name": "Логос — стенд", "featured_materials": []}}, public=True)
            if path.startswith("/api/"):
                return self.respond({"detail": "Fixture route unavailable"}, 404, path.startswith("/api/public/"))
            target = Path(self.translate_path(path))
            if not target.is_file() and not Path(path).suffix:
                self.path = "/index.html"
            return super().do_GET()

        def do_PUT(self):
            if urlsplit(self.path).path != "/api/editor/pages":
                return self.respond({"detail": "Fixture route unavailable"}, 404)
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            slug = body["slug"]
            with fixture.lock:
                fixture.writes.append(deepcopy(body))
            fixture.wait("PUT", slug)
            with fixture.lock:
                previous = fixture.rows.get(slug)
                expected = previous["version"] if previous else 0
                if body["expected_version"] != expected:
                    return self.respond({"detail": "Version conflict"}, 409)
                item = {"slug": slug, "title": body["title"], "seo_title": body["seo_title"],
                        "seo_description": body["seo_description"],
                        "paragraphs": body["text"].split("\n\n"), "is_published": body["is_published"],
                        "version": expected + 1}
                fixture.rows[slug] = item
            return self.respond({"item": item})

    return Handler


def wait_gate(page, gate):
    deadline = monotonic() + 5
    while not gate.started.is_set() and monotonic() < deadline:
        # Keep Playwright's own route dispatcher running while waiting for the
        # exact server-side condition, not a guessed network delay.
        page.wait_for_timeout(20)
    assert gate.started.is_set(), "Synthetic request did not reach its gate"


def flush(page):
    # A completed response is network completion, then wait for Vue to apply
    # the promise continuation and its DOM update (not an arbitrary sleep).
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")


def run_browser(origin, fixture):
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(ignore_https_errors=True, viewport={"width": 390, "height": 900})
        try:
            context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
            page = context.new_page()
            page.goto(origin + "/editor/settings")
            page.get_by_role("tab", name="Страницы", exact=True).click()
            heading = page.get_by_role("heading", name="Информационные страницы")
            expect(heading).to_be_visible()
            form = page.locator("form").filter(has=heading)
            choose = form.locator("select")
            address = form.get_by_label("Адрес", exact=True)
            title = form.get_by_label("Название", exact=True)
            content = form.get_by_label("Текст", exact=True)
            submit = form.get_by_role("button", name="Сохранить страницу")
            # R01 exact reproduction: A withheld, B arrives first, A arrives late.
            gate = fixture.delay("GET", "a")
            try:
                choose.select_option("a")
                wait_gate(page, gate)
                loading_blocked = submit.is_disabled()
                choose.select_option("b")
                expect(title).to_have_value("Контакты")
                with page.expect_request_finished(lambda r: r.url.endswith("/api/editor/pages/a")):
                    gate.release.set()
                flush(page)
                selected_slug = choose.input_value()
                loaded_slug = address.input_value()
                title.fill("Контакты — новые данные")
                with page.expect_request_finished(lambda r: r.method == "PUT" and r.url.endswith("/api/editor/pages")):
                    submit.click()
                expect(submit).to_be_enabled()
                write = fixture.snapshot()[-1]
                assert (selected_slug, loaded_slug, write["slug"], write["title"]) == (
                    "b", "b", "b", "Контакты — новые данные"
                ), f"R01: selected={selected_slug}, form={loaded_slug}, PUT={write['slug']} title={write['title']}"
                assert loading_blocked, "Save must be blocked before selected page loads"
            finally:
                gate.release.set()
            print("PASS reverse GET: selected B, B form, PUT B; save blocked while loading")
            # B save completes while A is being edited: never switch back or erase A.
            gate = fixture.delay("PUT", "b")
            try:
                expect(title).to_have_value("Контакты — новые данные")
                title.fill("Контакты — ещё правка")
                submit.click()
                wait_gate(page, gate)
                choose.select_option("a")
                expect(title).to_have_value("О проекте")
                title.fill("О проекте — новая правка")
                content.fill("Новый текст A")
                with page.expect_request_finished(lambda r: r.method == "PUT" and r.url.endswith("/api/editor/pages")):
                    gate.release.set()
                flush(page)
                expect(choose).to_have_value("a")
                expect(title).to_have_value("О проекте — новая правка")
                expect(content).to_have_value("Новый текст A")
                expect(submit).to_be_enabled()
                with page.expect_request_finished(lambda r: r.method == "PUT" and r.url.endswith("/api/editor/pages")):
                    submit.click()
                expect(submit).to_be_enabled()
                assert fixture.snapshot()[-1]["slug"] == "a"
                assert fixture.snapshot()[-1]["expected_version"] == 3
            finally:
                gate.release.set()
            print("PASS delayed save/navigation: A stays selected, new edits retained")
            # Same selection edits made during a request: retain text AND advance version.
            gate = fixture.delay("PUT", "a")
            try:
                title.fill("Версия A — первая")
                submit.click()
                wait_gate(page, gate)
                title.fill("Версия A — следующая")
                content.fill("Следующий текст")
                with page.expect_request_finished(lambda r: r.method == "PUT" and r.url.endswith("/api/editor/pages")):
                    gate.release.set()
                flush(page)
                expect(title).to_have_value("Версия A — следующая")
                expect(content).to_have_value("Следующий текст")
                expect(submit).to_be_enabled()
                with page.expect_request_finished(lambda r: r.method == "PUT" and r.url.endswith("/api/editor/pages")):
                    submit.click()
                assert fixture.snapshot()[-1]["expected_version"] == 5
                assert fixture.snapshot()[-1]["title"] == "Версия A — следующая"
                expect(submit).to_be_enabled()
                expect(choose).to_have_value("a")
            finally:
                gate.release.set()
            print("PASS same-page pending save: new edits preserved, next version used")
            # New blank page stays independent from a previous outstanding selection.
            gate = fixture.delay("GET", "b")
            try:
                choose.select_option("b")
                wait_gate(page, gate)
                expect(submit).to_be_disabled()
                choose.select_option("")
                expect(address).to_have_value("")
                address.fill("new-page")
                title.fill("Новая страница")
                with page.expect_request_finished(lambda r: r.url.endswith("/api/editor/pages/b")):
                    gate.release.set()
                flush(page)
                expect(choose).to_have_value("")
                expect(address).to_have_value("new-page")
                expect(title).to_have_value("Новая страница")
            finally:
                gate.release.set()
            print("PASS new page after delayed existing-page response")
            gate = fixture.delay("GET", "a")
            try:
                choose.select_option("a")
                wait_gate(page, gate)
                choose.select_option("b")
                expect(title).to_have_value("Контакты — ещё правка")
                with fixture.lock:
                    fixture.rows["a"]["title"] = "Актуальная версия A"
                    fixture.rows["a"]["version"] += 1
                choose.select_option("a")
                expect(title).to_have_value("Актуальная версия A")
                with page.expect_request_finished(lambda r: r.url.endswith("/api/editor/pages/a")):
                    gate.release.set()
                flush(page)
                expect(title).to_have_value("Актуальная версия A")
            finally:
                gate.release.set()
            print("PASS A-B-A repeated identity: stale generation cannot overwrite newer A")
            with fixture.lock:
                fixture.read_overrides["b"] = deepcopy(fixture.rows["a"])
            choose.select_option("b")
            expect(form.get_by_text("Сервер вернул другую страницу.", exact=True)).to_be_visible()
            expect(submit).to_be_disabled()
            expect(address).to_have_value("")
            form.get_by_role("button", name="Повторить загрузку").click()
            expect(title).to_have_value("Контакты — ещё правка")
            expect(submit).to_be_enabled()
            print("PASS mismatched response rejected, retry loads exact selection")

            choose.select_option("")
            address.fill("created-late")
            title.fill("Новое название")
            content.fill("Начальный текст")
            gate = fixture.delay("PUT", "created-late")
            try:
                submit.click()
                wait_gate(page, gate)
                expect(address).to_have_attribute("readonly", "")
                title.fill("Правка после создания")
                content.fill("Дополненный текст")
                with page.expect_request_finished(lambda r: r.method == "PUT" and r.url.endswith("/api/editor/pages")):
                    gate.release.set()
                expect(submit).to_be_enabled()
                expect(choose).to_have_value("created-late")
                expect(title).to_have_value("Правка после создания")
                expect(content).to_have_value("Дополненный текст")
                with page.expect_request_finished(lambda r: r.method == "PUT" and r.url.endswith("/api/editor/pages")):
                    submit.click()
                assert fixture.snapshot()[-1]["slug"] == "created-late"
                assert fixture.snapshot()[-1]["expected_version"] == 1
            finally:
                gate.release.set()
            print("PASS newly created page binds saved identity while keeping subsequent changes")
        finally:
            context.close()
            browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--port", type=int, default=19473)
    args = parser.parse_args()
    dist = args.dist.resolve(strict=True)
    if not (dist / "index.html").is_file() or not 1024 <= args.port <= 65534:
        parser.error("Built local dist and unprivileged loopback port required")
    fixture = Fixture()
    with TemporaryDirectory(prefix="logos-r01-smoke-") as work:
        cert, key = str(Path(work) / "cert.pem"), str(Path(work) / "key.pem")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                        "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
                        "-keyout", key, "-out", cert], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler_class(dist, fixture)) as server:
            tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert, key)
            server.socket = tls.wrap_socket(server.socket, server_side=True)
            worker = Thread(target=server.serve_forever)
            worker.start()
            try:
                run_browser(f"https://127.0.0.1:{args.port}", fixture)
            finally:
                with fixture.lock:
                    for gate in fixture.gates.values():
                        gate.release.set()
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    main()
