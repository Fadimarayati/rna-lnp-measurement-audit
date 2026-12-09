"""Optional browser acceptance test. Requires Playwright and local Chrome.

Runs against a temporary workspace and never opens or modifies a personal profile.
"""

import json
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import server
from audit import load_catalog, verify
from playwright.sync_api import sync_playwright
from workspace import Workspace


def run():
    with tempfile.TemporaryDirectory() as temp:
        ws = Workspace(Path(temp) / "test.sqlite3")
        with server(load_catalog(), ws, 0) as http, sync_playwright() as pw:
            worker = threading.Thread(target=http.serve_forever, daemon=True)
            worker.start()
            url = f"http://127.0.0.1:{http.server_port}"
            browser = pw.chromium.launch(channel="chrome", headless=True)
            try:
                tab = browser.new_page(viewport={"width": 1420, "height": 980})
                errors = []
                external = []
                tab.on("pageerror", lambda error: errors.append(str(error)))
                tab.on(
                    "request",
                    lambda req: (
                        external.append(req.url)
                        if urlparse(req.url).hostname not in ("127.0.0.1", None)
                        else None
                    ),
                )
                tab.goto(url)
                tab.get_by_role("heading", name="Different quantities").wait_for()
                tab.get_by_role("button", name="Explore the denominators").click()
                tab.locator("#occupancy").fill("80")
                tab.get_by_text("80 / 100 = 80%").wait_for()
                tab.get_by_role("button", name="Close dialog").click()
                tab.locator("#case").select_option("1")
                tab.get_by_role("heading", name="Directly comparable").wait_for()
                tab.get_by_text("0 percentage points", exact=True).wait_for()
                tab.get_by_role("button", name="Export audit").click()
                with tab.expect_download() as d:
                    tab.get_by_role("button", name="Save replay packet").click()
                assert verify(
                    json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
                )
                tab.locator("#mask").check()
                tab.get_by_role("button", name="Assess this pair").click()
                tab.locator("#who").fill("Acceptance check")
                tab.locator("#judgment").select_option("direct")
                tab.locator("#why").fill(
                    "The two exhaustive classes share a denominator."
                )
                tab.get_by_role("button", name="Save assessment").click()
                tab.get_by_text("Assessment saved to the local ledger.").wait_for()
                tab.get_by_role("button", name="Review ledger", exact=True).click()
                tab.get_by_text(
                    "The two exhaustive classes share a denominator."
                ).wait_for()
                with tab.expect_download() as d:
                    tab.get_by_role("button", name="Download reviewed packet").click()
                assert verify(
                    json.loads(Path(d.value.path()).read_text(encoding="utf-8"))
                )
                tab.get_by_role("button", name="Evidence library").click()
                tab.locator("#search").fill("Miller")
                tab.get_by_text("4 matching records").wait_for()
                tab.get_by_role("button", name="Inspect", exact=True).first.click()
                tab.get_by_role("link", name="Open original source").wait_for()
                tab.keyboard.press("Escape")
                tab.get_by_role("button", name="Add evidence").click()
                tab.locator("#field-id").fill("TEST1")
                tab.locator("#field-label").fill("Unspecified published percentage")
                tab.locator("#field-kind").select_option("unextracted")
                tab.locator("#field-sample").fill("Unresolved sample")
                tab.locator("#field-locator").fill("Test fixture")
                tab.locator("#field-note").fill(
                    "Unresolved definition used to exercise local curation."
                )
                tab.get_by_role("button", name="Validate and save locally").click()
                tab.get_by_text("Measurement saved locally.").wait_for()
                tab.locator("#search").fill("TEST1")
                tab.get_by_text("1 matching record").wait_for()
                tab.get_by_role("button", name="Pair atlas").click()
                tab.get_by_role("button", name="Directly comparable").click()
                tab.get_by_text("2 matching pairs").wait_for()
                tab.get_by_role("button", name="Audit pair").first.click()
                tab.locator("#mask").uncheck()
                tab.get_by_role("heading", name="Directly comparable").wait_for()
                tab.set_viewport_size({"width": 390, "height": 844})
                assert tab.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                for view in ["Evidence library", "Pair atlas", "Review ledger"]:
                    tab.get_by_role("button", name=view, exact=True).click()
                    tab.get_by_role("heading", name=view, exact=True).wait_for()
                    assert tab.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    ), view
                assert not errors, errors
                assert not external, external
                print(
                    "Passed desktop, mobile, search, curation, denominator model, review persistence and exported packet replay."
                )
            finally:
                browser.close()
                http.shutdown()
                worker.join()


if __name__ == "__main__":
    run()
