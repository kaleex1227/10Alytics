"""Browser smoke test for index.html. Skipped if Playwright or a browser is not installed.

Setup once:  pip install playwright && playwright install chromium   (or set CHROME_PATH to a local Chrome)
Run:         python -m pytest -q tests/test_app.py
"""
import os
import pathlib

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
APP = pathlib.Path(__file__).resolve().parent.parent / "index.html"


@pytest.fixture(scope="module")
def page():
    with sync_api.sync_playwright() as p:
        try:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None)
        except Exception as error:
            pytest.skip(f"no browser available: {error}")
        page = browser.new_page(viewport={"width": 400, "height": 860})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text))
        page.goto(APP.as_uri())
        page.wait_for_timeout(800)
        page.errors = errors
        yield page
        browser.close()


def test_loads_without_errors_or_console_output(page):
    assert page.errors == []


def test_shows_demo_data_banner(page):
    assert "Demo data" in page.inner_text(".banner")


def test_lists_28_regions(page):
    assert page.locator("#region-list .row").count() == 28


def test_country_filter_narrows_the_list(page):
    page.click("text=Kenya")
    assert page.locator("#region-list .row").count() == 4
    page.click("text=All 7 countries")


def test_region_details_open_and_close_with_escape(page):
    page.click("#region-list .row >> nth=0")
    page.wait_for_timeout(400)
    assert page.locator("body.sheet-open").count() == 1
    page.keyboard.press("Escape")
    page.wait_for_timeout(400)
    assert page.locator("body.sheet-open").count() == 0


def test_pharmacist_can_approve_and_observer_cannot(page):
    page.click("#tab-actions")
    first = page.locator(".btn[data-id]").first
    first.click()
    page.wait_for_timeout(900)
    assert "Approved" in first.inner_text()
    page.select_option("#role", "obs")
    assert page.locator(".btn[data-id] >> text=Pharmacist only").count() > 0
    page.select_option("#role", "pharm")


def test_quarter_replay_changes_the_numbers(page):
    page.click("#tab-regions")
    before = page.inner_text("#q-label")
    page.click("#prev")
    page.wait_for_timeout(300)
    assert page.inner_text("#q-label") != before


def test_method_tab_labels_real_and_simulated_figures(page):
    page.click("#tab-method")
    method = page.locator("#method")
    assert "Simulated waste vs published figures" in method.inner_text()
    assert "real, published" in method.inner_text()           # column labels say which figures are real
    ethiopia = method.locator("tbody tr").filter(has=page.locator("td:text-is(\"Ethiopia\")"))
    assert ethiopia.locator("a").count() == 4                 # four published rates, each linked to its source
    assert "$4.67" in method.inner_text()          # cited UNICEF price for amoxicillin
