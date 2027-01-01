"""Optional actual same-origin backend browser smoke; only a disposable local stand.

Supply the synthetic admin credentials via environment, after migration 0010 and
explicit operator bootstrap of a synthetic account. The frontend is real built
output hosted on the same origin as the actual backend. This creates synthetic
editor users and drafts; the stand database is disposable, never production.
"""
import argparse
import os
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    origin = args.origin
    parsed = urlsplit(origin)
    if (os.getenv("LOGOS_EDITOR_SMOKE") != "1" or parsed.scheme != "https"
            or parsed.hostname != "127.0.0.1" or not parsed.port or origin != f"https://127.0.0.1:{parsed.port}"):
        parser.error("Explicit disposable loopback HTTPS stand required")
    login = os.environ["LOGOS_EDITOR_SMOKE_LOGIN"]
    password = os.environ["LOGOS_EDITOR_SMOKE_PASSWORD"]
    prefix = "fixture-" + uuid4().hex[:12]
    synthetic_password = "test-" + uuid4().hex
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for width in (390, 1280):
                name = prefix + "-author-" + str(width)
                def context():
                    # Trust exception belongs only to the explicitly isolated
                    # self-signed loopback stand; no outside origin requests.
                    ctx = browser.new_context(viewport={"width": width, "height": 920}, ignore_https_errors=True)
                    ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/") else route.abort())
                    return ctx
                ctx = context()
                try:
                    page = ctx.new_page()
                    page.goto(origin + "/editor")
                    expect(page.get_by_role("heading", name="Вход в редакцию")).to_be_visible()
                    page.locator("#editor-login").fill(login)
                    page.locator("#editor-password").fill(password)
                    page.get_by_role("button", name="Войти", exact=True).click()
                    expect(page.get_by_role("button", name="Пользователи", exact=True)).to_be_visible()
                    page.get_by_role("button", name="Пользователи", exact=True).click()
                    expect(page.get_by_role("heading", name="Пользователи редакции")).to_be_visible()
                    page.get_by_label("Имя", exact=True).fill("Редакционный пользователь")
                    page.get_by_label("Логин", exact=True).fill(name)
                    page.get_by_label("Роль нового сотрудника", exact=True).select_option("author")
                    page.get_by_label("Начальный пароль").fill(synthetic_password)
                    page.get_by_role("button", name="Добавить", exact=True).click()
                    expect(page.get_by_text(name, exact=False)).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
                    page.get_by_role("button", name="Журнал", exact=True).click()
                    expect(page.get_by_text("Создан пользователь: Автор", exact=True).first).to_be_visible()
                    if args.screenshots:
                        args.screenshots.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=str(args.screenshots / f"admin-{width}.png"), full_page=True)
                finally:
                    ctx.close()
                ctx = context()
                try:
                    page = ctx.new_page()
                    draft_posts = []
                    page.on("request", lambda req: draft_posts.append(req.post_data_json) if req.method == "POST" and urlsplit(req.url).path == "/api/editor/drafts" else None)
                    page.goto(origin + "/editor")
                    page.locator("#editor-login").fill(name)
                    page.locator("#editor-password").fill(synthetic_password)
                    page.get_by_role("button", name="Войти", exact=True).click()
                    page.get_by_role("button", name="Новая статья", exact=True).click()
                    expect(page.get_by_role("heading", name="Новая статья")).to_be_visible()
                    assert not draft_posts
                    expect(page.get_by_role("button", name="Пользователи", exact=True)).to_have_count(0)
                    expect(page.get_by_role("button", name="Новая рубрика", exact=True)).to_have_count(0)
                    page.locator("#editor-title").fill("Мой материал " + str(width))
                    page.locator("#editor-body").fill("<p>Синтетический текст</p>")
                    page.get_by_role("tab", name="Публикация", exact=True).click()
                    page.locator("#create-slug").fill(prefix + "-own-" + str(width))
                    page.get_by_role("tab", name="Сведения и источники", exact=True).click()
                    page.get_by_label("Аннотация", exact=True).fill("Синтетическая аннотация")
                    page.get_by_role("button", name="Сохранить черновик", exact=True).click()
                    expect(page.get_by_role("heading", name="Черновик материала")).to_be_visible()
                    expect(page.locator("#editor-body")).to_have_value("<p>Синтетический текст</p>")
                    page.get_by_role("tab", name="Сведения и источники", exact=True).click()
                    expect(page.get_by_label("Аннотация", exact=True)).to_have_value("Синтетическая аннотация")
                    assert len(draft_posts) == 1 and draft_posts[0]["metadata"]["abstract"] == "Синтетическая аннотация"
                    expect(page.get_by_role("button", name="Опубликовать", exact=True)).to_have_count(0)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
                finally:
                    ctx.close()
                print(f"PASS width={width}: real HTTPS admin creation/audit, author scoped draft and hidden controls")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
