"""Capture README screenshots from a running app. Used by .github/workflows/screenshots.yml."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

UI = "http://localhost:5173"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "docs/screenshots")
PROMPT = "Write FizzBuzz to 15, add a pytest test and run it"

OUT.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1000, "height": 620}, device_scale_factor=2, color_scheme="light")
    page.goto(UI)
    page.get_by_label("Task").fill(PROMPT)
    page.screenshot(path=OUT / "home.png")
    page.get_by_role("button", name="Run agents").click()
    page.locator(".run-head .pill.done").wait_for(timeout=180_000)
    page.locator(".projects .pill.done").wait_for()
    page.locator("section.card").screenshot(path=OUT / "run.png")
    page.emulate_media(color_scheme="dark")
    page.set_viewport_size({"width": 1000, "height": 900})
    page.locator("section.card").scroll_into_view_if_needed()
    page.screenshot(path=OUT / "dark.png")
    browser.close()
print("saved", sorted(f.name for f in OUT.iterdir()))
