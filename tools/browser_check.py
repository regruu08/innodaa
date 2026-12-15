"""Optional Chromium smoke test. Run against a local, live workbench."""

import argparse
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright


def check(port: int = 7873) -> None:
    """Check live interactions, keyboard navigation and responsive layouts."""
    errors = []
    with sync_playwright() as playwright, TemporaryDirectory() as tmp:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(120_000)
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(f"http://127.0.0.1:{port}/")
        expect(page.locator("#choices button")).to_have_count(5)
        for width in (320, 390, 820, 960, 1400):
            page.set_viewport_size({"width": width, "height": 920})
            for choice in page.locator("#choices button").all():
                choice.click()
                expect(choice).to_have_attribute("aria-pressed", "true")
                if page.evaluate("document.documentElement.scrollWidth") > width:
                    raise RuntimeError(f"Page overflow at {width}px")
        page.locator("#guide").click()
        expect(page.locator("dialog")).to_be_visible()
        page.keyboard.press("Escape")
        page.locator("#portfolio").click()
        page.locator("#body .choice").nth(1).click()
        expect(page.locator("#title")).to_have_text("Prompt retry limit")
        for tab in ("instruction", "patch", "tests", "overview"):
            page.locator('[aria-selected="true"]').press("ArrowRight")
            expect(page.locator("#" + tab)).to_have_attribute("aria-selected", "true")
        for action, title in (
            ("inspect", "Repository inspection"),
            ("verify", "Batch verified"),
            ("mutate", "Mutation caught"),
        ):
            page.locator("#" + action).click()
            expect(page.locator("dialog")).to_be_visible(timeout=120_000)
            expect(page.locator("#dialogTitle")).to_have_text(title)
            page.locator("#close").click()
        page.locator("#generate").click()
        with page.expect_download(timeout=120_000) as downloaded:
            page.locator("#live a").click()
        filename = Path(tmp) / "package.zip"
        downloaded.value.save_as(filename)
        with zipfile.ZipFile(filename) as archive:
            if archive.testzip() or "click-prompt-retry-limit/task.toml" not in archive.namelist():
                raise ValueError("Invalid download")
        page.locator("#tests").click()
        expect(page.locator("#detail")).to_contain_text("test_prompt_mixed_failures_share_budget")
        page.locator("#overview").click()
        page.get_by_text("View archive", exact=True).click()
        expect(page.locator("#live a")).to_have_count(0)
        expect(page.locator("#detail")).to_contain_text("Archived trials")
        page.get_by_text("View live run", exact=True).click()
        expect(page.locator("#detail")).to_contain_text("Local results")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#compose").click()
        page.locator("#choose-target").select_option("argument")
        page.locator("#choose-transform").select_option("compact")
        page.locator("#choose-guard").select_option("max_total")
        expect(page.locator(".preview")).to_contain_text("click-argument-compact-max-total")
        page.locator("#build").click()
        expect(page.locator("#created")).to_be_visible(timeout=120_000)
        expect(page.locator("#title")).to_contain_text("Compact values")
        page.locator("#instruction").click()
        expect(page.locator("#detail")).to_contain_text("max_total")
        page.locator("#tests").click()
        expect(page.locator("#detail")).to_contain_text("test_click_argument_compact_max_total")
        expect(page.locator("#detail")).not_to_contain_text("test_prompt")
        page.locator("#mutate").click()
        expect(page.locator("#dialogTitle")).to_have_text("Mutation caught", timeout=120_000)
        expect(page.locator("#body")).to_contain_text("max_total")
        if page.evaluate("document.documentElement.scrollWidth") > 390:
            raise RuntimeError("Composed task overflows mobile viewport")
        browser.close()
        if errors:
            raise RuntimeError(errors)
        print("Five layouts and all workbench actions passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=7873)
    check(parser.parse_args().port)
