"""Exact HTML source assertions for earlier draft/race regression fixtures.

The user-visible default is WYSIWYG. These older scenarios intentionally set
literal HTML payloads, and therefore exercise the optional source control.
The dedicated visual-editor smoke tests exercise actual formatting and paste.
"""
from playwright.sync_api import expect


def fill_html(page, value):
    page.get_by_role('button', name='HTML-исходник', exact=True).click()
    node = page.locator('#editor-body-source')
    expect(node).to_be_visible()
    node.fill(value)
    page.get_by_role('button', name='HTML-исходник', exact=True).click()
    expect(page.locator('#editor-body')).to_be_visible()


def expect_html(page, value):
    expect(page.locator('#editor-body')).to_have_count(1)
    selected = page.get_by_role('tab', selected=True)
    old_tab = selected.inner_text() if selected.count() == 1 else 'Текст'
    if old_tab != 'Текст':
        page.get_by_role('tab', name='Текст', exact=True).click()
    page.get_by_role('button', name='HTML-исходник', exact=True).click()
    expect(page.locator('#editor-body-source')).to_have_value(value)
    page.get_by_role('button', name='HTML-исходник', exact=True).click()
    expect(page.locator('#editor-body')).to_be_visible()
    if old_tab != 'Текст':
        page.get_by_role('tab', name=old_tab, exact=True).click()
